"""Evidence-bundle replay without invoking the original solver or provider."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .errors import ReplayError, TaskValidationError
from .evidence import (
    REPLAY_SCHEMA_VERSION,
    check_artifact_integrity,
    load_evidence_bundle,
    write_json,
)
from .hashing import hash_directory
from .models import VerificationResult
from .runner import status_for_verification
from .task import task_from_evidence
from .verifiers.infra import InfrastructureConfigVerifier


@dataclass(frozen=True)
class ReplayOutput:
    bundle_dir: Path
    replay_json_path: Path
    replay_report_path: Path
    replay_passed: bool
    original_status: str
    reverified_status: str
    verification: VerificationResult

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "practicum.replay-output/v1alpha1",
            "bundle_dir": str(self.bundle_dir),
            "replay_json_path": str(self.replay_json_path),
            "replay_report_path": str(self.replay_report_path),
            "replay_passed": self.replay_passed,
            "original_status": self.original_status,
            "reverified_status": self.reverified_status,
            "verification": self.verification.to_dict(),
        }


def _finite_json_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return not isinstance(value, float) or math.isfinite(value)


def _numeric_comparisons_by_check(verification: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    comparisons: dict[str, Mapping[str, Any]] = {}
    checks = verification.get("checks")
    if not isinstance(checks, list):
        return comparisons
    for check in checks:
        if not isinstance(check, Mapping):
            continue
        check_id = check.get("id")
        evidence = check.get("evidence")
        if not isinstance(check_id, str) or not isinstance(evidence, Mapping):
            continue
        numeric = evidence.get("numeric_comparison")
        if isinstance(numeric, Mapping):
            comparisons[check_id] = numeric
    return comparisons


def compare_numeric_regression_bands(
    original_verification: Mapping[str, Any],
    reverified_verification: Mapping[str, Any],
) -> dict[str, Any]:
    """Compare frozen numeric fixtures between original and replay verification."""

    original = _numeric_comparisons_by_check(original_verification)
    reverified = _numeric_comparisons_by_check(reverified_verification)
    failures: list[dict[str, Any]] = []
    checked_count = 0
    skipped_count = 0

    for check_id, original_numeric in sorted(original.items()):
        if "regression_fixture" not in original_numeric:
            checked_count += 1
            failures.append({"check_id": check_id, "reason": "missing original regression fixture"})
            continue
        original_fixture = original_numeric["regression_fixture"]
        if original_fixture is None:
            skipped_count += 1
            continue
        checked_count += 1
        if not isinstance(original_fixture, Mapping):
            failures.append({"check_id": check_id, "reason": "original regression fixture is not an object"})
            continue
        expected_value = original_fixture.get("value")
        band = original_fixture.get("band")
        if not _finite_json_number(expected_value) or not _finite_json_number(band) or band < 0:
            failures.append({"check_id": check_id, "reason": "original regression fixture has invalid value or band"})
            continue

        reverified_numeric = reverified.get(check_id)
        if reverified_numeric is None:
            failures.append({"check_id": check_id, "reason": "missing re-verified numeric comparison"})
            continue
        contract_mismatches = [
            field
            for field in ("reference", "tolerance", "tolerance_reason")
            if reverified_numeric.get(field) != original_numeric.get(field)
        ]
        if contract_mismatches:
            failures.append(
                {
                    "check_id": check_id,
                    "reason": "numeric comparison contract mismatch",
                    "fields": contract_mismatches,
                }
            )
            continue
        reverified_fixture = reverified_numeric.get("regression_fixture")
        if not isinstance(reverified_fixture, Mapping):
            failures.append({"check_id": check_id, "reason": "missing re-verified regression fixture"})
            continue
        actual_value = reverified_fixture.get("value")
        if not _finite_json_number(actual_value):
            failures.append({"check_id": check_id, "reason": "re-verified regression fixture has invalid value"})
            continue

        absolute_drift = abs(actual_value - expected_value)
        if absolute_drift > band:
            failures.append(
                {
                    "check_id": check_id,
                    "reason": "numeric regression fixture drift exceeds band",
                    "expected_value": expected_value,
                    "actual_value": actual_value,
                    "absolute_drift": absolute_drift,
                    "band": band,
                }
            )

    passed = not failures
    if failures:
        detail = "one or more numeric regression bands failed"
    elif checked_count:
        detail = f"{checked_count} numeric regression bands within fixture bands"
    else:
        detail = "no frozen numeric regression fixtures present"
    return {
        "passed": passed,
        "checked_count": checked_count,
        "skipped_count": skipped_count,
        "failures": failures,
        "detail": detail,
    }


def _utc_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _render_replay_report(result: dict[str, Any]) -> str:
    lines = [
        f"# Practicum replay report: {result['bundle_id']}",
        "",
        f"- Replay passed: `{result['replay_passed']}`",
        f"- Original status: `{result['original_status']}`",
        f"- Re-verified status: `{result['reverified_status']}`",
        f"- Artifact integrity: `{result['checks']['artifact_integrity']['passed']}`",
        f"- Input hash match: `{result['checks']['input_hash']['passed']}`",
        "",
        "Replay used the embedded task specification and bundled final artifacts only; no solver or provider was invoked.",
        "",
        "| Check | Passed | Detail |",
        "|---|---:|---|",
    ]
    for name, check in result["checks"].items():
        detail = check.get("detail", "")
        lines.append(f"| `{name}` | `{check['passed']}` | {detail} |")
    lines.append("")
    verification = result.get("verification") or {}
    if verification:
        lines.extend(
            [
                "## Re-verification checks",
                "",
                "| Check | Result | Message |",
                "|---|---:|---|",
            ]
        )
        for check in verification.get("checks", []):
            message = str(check.get("message", "")).replace("|", "\\|").replace("\n", "<br>")
            lines.append(f"| `{check.get('id')}` | {'PASS' if check.get('passed') else 'FAIL'} | {message} |")
        lines.append("")
    return "\n".join(lines)


def replay_bundle(reference: str | Path, *, out_dir: str | Path | None = None) -> ReplayOutput:
    """Re-verify a portable evidence bundle.

    Replay validates artifact hashes, recomputes the bundled input file-set
    hash, reconstructs the embedded machine-readable task, and reruns the
    independent verifier against ``artifacts/final``.  It does not consult the
    original fixture path and does not instantiate or invoke any provider.
    """

    bundle_dir, evidence = load_evidence_bundle(reference)
    task_section = evidence.get("task")
    if not isinstance(task_section, dict) or not isinstance(task_section.get("spec"), dict):
        raise ReplayError("evidence bundle does not contain an embedded task specification")
    task = task_from_evidence(task_section["spec"])

    artifact_integrity = check_artifact_integrity(bundle_dir, evidence)
    input_root = bundle_dir / "artifacts" / "input"
    input_check: dict[str, Any]
    if input_root.is_symlink():
        input_check = {
            "passed": False,
            "expected_sha256": evidence.get("input", {}).get("sha256"),
            "actual_sha256": None,
            "detail": "artifacts/input is a symlink and was not scanned",
        }
    elif input_root.is_dir():
        expected_input_hash = evidence.get("input", {}).get("sha256")
        try:
            actual_input_hash, _manifest = hash_directory(input_root)
        except (OSError, TaskValidationError) as exc:
            input_check = {
                "passed": False,
                "expected_sha256": expected_input_hash,
                "actual_sha256": None,
                "detail": f"bundled input could not be hashed safely: {exc}",
            }
        else:
            input_passed = actual_input_hash == expected_input_hash
            input_check = {
                "passed": input_passed,
                "expected_sha256": expected_input_hash,
                "actual_sha256": actual_input_hash,
                "detail": "bundled input hash matches evidence" if input_passed else "bundled input hash mismatch",
            }
    else:
        input_check = {
            "passed": False,
            "expected_sha256": evidence.get("input", {}).get("sha256"),
            "actual_sha256": None,
            "detail": "artifacts/input is missing",
        }

    final_root = bundle_dir / "artifacts" / "final"
    if final_root.is_symlink():
        raise ReplayError("evidence bundle artifacts/final must not be a symlink")
    if not final_root.is_dir():
        raise ReplayError("evidence bundle does not contain artifacts/final")
    verifier = InfrastructureConfigVerifier()
    try:
        verification = verifier.verify(task, final_root)
    except (OSError, TypeError, ValueError) as exc:
        verification = VerificationResult(
            verifier.name,
            False,
            (),
            completed=False,
            error=f"verifier internal error ({type(exc).__name__}): {exc}",
        )
    reverified_status, reverified_reason = status_for_verification(verification)
    original_status = str(evidence.get("outcome", {}).get("status"))
    status_match = reverified_status.value == original_status

    checks = {
        "artifact_integrity": {
            **artifact_integrity,
            "detail": "all declared artifact hashes match" if artifact_integrity["passed"] else "one or more artifact hashes do not match",
        },
        "input_hash": input_check,
        "verification_completed": {
            "passed": verification.completed,
            "detail": "independent verifier completed" if verification.completed else str(verification.error),
        },
        "status_consistency": {
            "passed": status_match,
            "expected_status": original_status,
            "actual_status": reverified_status.value,
            "detail": reverified_reason,
        },
        "numeric_regression_bands": compare_numeric_regression_bands(
            evidence.get("verification") if isinstance(evidence.get("verification"), Mapping) else {},
            verification.to_dict(),
        ),
    }
    replay_passed = all(check["passed"] for check in checks.values())
    result = {
        "schema_version": REPLAY_SCHEMA_VERSION,
        "bundle_id": evidence.get("bundle_id"),
        "replayed_at": _utc_iso(),
        "replay_passed": replay_passed,
        "original_status": original_status,
        "reverified_status": reverified_status.value,
        "reverified_reason": reverified_reason,
        "checks": checks,
        "verification": verification.to_dict(),
        "provider_invoked": False,
        "solver_invoked": False,
    }

    output_root = Path(out_dir) if out_dir is not None else bundle_dir
    output_root.mkdir(parents=True, exist_ok=True)
    replay_json = output_root / "replay.json"
    write_json(replay_json, result)
    replay_report = output_root / "replay-report.md"
    replay_report.write_text(_render_replay_report(result), encoding="utf-8", newline="\n")
    return ReplayOutput(
        bundle_dir=bundle_dir,
        replay_json_path=replay_json,
        replay_report_path=replay_report,
        replay_passed=replay_passed,
        original_status=original_status,
        reverified_status=reverified_status.value,
        verification=verification,
    )
