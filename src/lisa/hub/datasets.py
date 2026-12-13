"""Hugging Face dataset pull and evidence-carrying dataset publication."""

from __future__ import annotations

import json
import math
import os
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from lisa.errors import EvidenceError
from lisa.evidence import EVIDENCE_SCHEMA_VERSION, load_evidence_bundle
from lisa.hashing import canonical_json, hash_manifest, sha256_bytes, sha256_file

from ._common import (
    download_snapshot,
    require_huggingface_hub,
    snapshot_manifest,
    validate_repo_id,
)
from .card import DEFAULT_REPRODUCTION_COMMAND, build_card

EVIDENCE_SUMMARY_SCHEMA_VERSION = "lisa.hub-evidence-summary/v1alpha1"
PUSH_RESULT_SCHEMA_VERSION = "lisa.hub-push-result/v1alpha1"


def pull_dataset(repo_id: str, dest: str | os.PathLike[str], revision: str | None = None) -> dict[str, Any]:
    """Resolve a dataset ref to a commit SHA, download that pinned snapshot, and hash its files."""

    snapshot_path, pinned_revision = download_snapshot(repo_id=repo_id, dest=dest, revision=revision, repo_type="dataset")
    return snapshot_manifest(
        snapshot_path,
        repo_id=repo_id,
        repo_type="dataset",
        revision=pinned_revision,
        requested_revision=revision,
    )


def _require_mapping(value: Any, field_name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise EvidenceError(f"{field_name} must be a mapping")
    return value


def _require_nonempty_string(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise EvidenceError(f"{field_name} must be a non-empty string")
    return value


def _nonnegative_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise EvidenceError(f"{field_name} must be a non-negative integer")
    return value


def _rate(passed: int, total: int) -> float | None:
    if total == 0:
        return None
    return round(passed / total, 6)


def _canonical_evidence_digest(evidence: Mapping[str, Any]) -> str:
    """Match the canonical evidence digest used by post-training provenance."""

    return sha256_bytes(canonical_json(evidence, pretty=False).encode("utf-8"))


def _verification_facts(value: Any, context: str) -> dict[str, Any] | None:
    if value is None:
        return None
    verification = _require_mapping(value, context)
    verifier = _require_nonempty_string(verification.get("verifier"), f"{context}.verifier")
    passed = verification.get("passed")
    if not isinstance(passed, bool):
        raise EvidenceError(f"{context}.passed must be a bool")
    completed = verification.get("completed", True)
    if not isinstance(completed, bool):
        raise EvidenceError(f"{context}.completed must be a bool")
    required_checks = _nonnegative_int(verification.get("required_checks", 0), f"{context}.required_checks")
    passed_checks = _nonnegative_int(verification.get("passed_checks", 0), f"{context}.passed_checks")
    if passed_checks > required_checks:
        raise EvidenceError(f"{context}.passed_checks must not exceed required_checks")
    return {
        "verifier": verifier,
        "passed": passed,
        "completed": completed,
        "required_checks": required_checks,
        "passed_checks": passed_checks,
    }


def _oracle_accumulator(verifier: str) -> dict[str, int | str]:
    return {
        "oracle": verifier,
        "final_verdict_count": 0,
        "final_passed_count": 0,
        "final_incomplete_count": 0,
        "iteration_verdict_count": 0,
        "iteration_passed_count": 0,
        "iteration_incomplete_count": 0,
        "iteration_required_check_count": 0,
        "iteration_passed_check_count": 0,
    }


def _add_oracle_facts(accumulator: dict[str, int | str], facts: Mapping[str, Any], *, final: bool) -> None:
    if final:
        accumulator["final_verdict_count"] += 1
        accumulator["final_passed_count"] += int(facts["passed"])
        accumulator["final_incomplete_count"] += int(not facts["completed"])
        return
    accumulator["iteration_verdict_count"] += 1
    accumulator["iteration_passed_count"] += int(facts["passed"])
    accumulator["iteration_incomplete_count"] += int(not facts["completed"])
    accumulator["iteration_required_check_count"] += facts["required_checks"]
    accumulator["iteration_passed_check_count"] += facts["passed_checks"]


def _finish_oracle_rows(accumulators: Mapping[str, dict[str, int | str]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for verifier in sorted(accumulators):
        row = dict(accumulators[verifier])
        final_count = int(row["final_verdict_count"])
        final_passed = int(row["final_passed_count"])
        iteration_count = int(row["iteration_verdict_count"])
        iteration_passed = int(row["iteration_passed_count"])
        check_count = int(row["iteration_required_check_count"])
        check_passed = int(row["iteration_passed_check_count"])
        row["final_pass_rate"] = _rate(final_passed, final_count)
        row["iteration_pass_rate"] = _rate(iteration_passed, iteration_count)
        row["iteration_check_pass_rate"] = _rate(check_passed, check_count)
        rows.append(row)
    return rows


def _normalize_bundle_references(
    evidence_bundle_paths: Sequence[str | os.PathLike[str]] | str | os.PathLike[str],
) -> tuple[Path, ...]:
    if isinstance(evidence_bundle_paths, (str, os.PathLike)):
        references = (evidence_bundle_paths,)
    elif isinstance(evidence_bundle_paths, Sequence):
        references = tuple(evidence_bundle_paths)
    else:
        raise TypeError("evidence_bundle_paths must be a path or a sequence of paths")
    if not references:
        raise ValueError("evidence_bundle_paths must not be empty when provided")
    paths: list[Path] = []
    for reference in references:
        if not isinstance(reference, (str, os.PathLike)):
            raise TypeError("evidence bundle references must be paths")
        if isinstance(reference, str) and not reference.strip():
            raise ValueError("evidence bundle references must not be empty")
        paths.append(Path(reference))
    return tuple(sorted(paths, key=lambda path: str(path)))


def summarize_evidence_bundles(
    evidence_bundle_paths: Sequence[str | os.PathLike[str]] | str | os.PathLike[str],
) -> dict[str, Any]:
    """Read evidence bundles and aggregate oracle, outcome, and digest provenance.

    The primary digest is the SHA-256 of the bundle's canonical JSON content,
    matching the evidence digest used by LISA's post-training dataset
    provenance.  The exact file SHA-256 is retained separately as
    ``evidence_file_sha256`` for byte-level audit of the original artifact.
    """

    references = _normalize_bundle_references(evidence_bundle_paths)
    bundles: list[dict[str, Any]] = []
    outcome_status_counts: dict[str, int] = {}
    oracle_accumulators: dict[str, dict[str, int | str]] = {}
    task_ids: set[str] = set()
    task_kinds: set[str] = set()
    final_verdict_count = 0
    final_passed_count = 0
    iteration_verdict_count = 0
    iteration_passed_count = 0

    for reference in references:
        bundle_dir, evidence = load_evidence_bundle(reference)
        evidence_path = bundle_dir / "evidence.json"
        evidence_digest = _canonical_evidence_digest(evidence)
        bundle_id = _require_nonempty_string(evidence.get("bundle_id"), "evidence bundle_id")
        task = _require_mapping(evidence.get("task"), "evidence task")
        outcome = _require_mapping(evidence.get("outcome"), "evidence outcome")
        iterations = evidence.get("iterations")
        if not isinstance(iterations, list):
            raise EvidenceError("evidence iterations must be a list")

        task_id = task.get("id")
        if isinstance(task_id, str) and task_id.strip():
            task_ids.add(task_id)
        else:
            task_id = None
        task_kind = task.get("kind")
        if isinstance(task_kind, str) and task_kind.strip():
            task_kinds.add(task_kind)
        else:
            task_kind = None
        outcome_status = _require_nonempty_string(outcome.get("status"), "evidence outcome.status")
        outcome_status_counts[outcome_status] = outcome_status_counts.get(outcome_status, 0) + 1

        final_facts = _verification_facts(evidence.get("verification"), "evidence verification")
        if final_facts is not None:
            final_verdict_count += 1
            final_passed_count += int(final_facts["passed"])
            accumulator = oracle_accumulators.setdefault(
                final_facts["verifier"],
                _oracle_accumulator(final_facts["verifier"]),
            )
            _add_oracle_facts(accumulator, final_facts, final=True)

        iteration_count = 0
        for index, raw_iteration in enumerate(iterations, start=1):
            iteration = _require_mapping(raw_iteration, f"evidence iteration {index}")
            facts = _verification_facts(iteration.get("verification"), f"evidence iteration {index} verification")
            if facts is None:
                continue
            iteration_count += 1
            iteration_verdict_count += 1
            iteration_passed_count += int(facts["passed"])
            accumulator = oracle_accumulators.setdefault(facts["verifier"], _oracle_accumulator(facts["verifier"]))
            _add_oracle_facts(accumulator, facts, final=False)

        bundles.append(
            {
                "bundle_id": bundle_id,
                "evidence_digest": evidence_digest,
                "evidence_file_sha256": sha256_file(evidence_path),
                "task_id": task_id,
                "task_kind": task_kind,
                "outcome_status": outcome_status,
                "final_verifier": final_facts["verifier"] if final_facts is not None else None,
                "final_passed": final_facts["passed"] if final_facts is not None else None,
                "iteration_count": len(iterations),
                "iteration_verdict_count": iteration_count,
            }
        )

    digests = sorted(bundle["evidence_digest"] for bundle in bundles)
    if len(digests) != len(set(digests)):
        raise EvidenceError("duplicate evidence bundle content is ambiguous publication provenance")

    return {
        "schema_version": EVIDENCE_SUMMARY_SCHEMA_VERSION,
        "evidence_schema_version": EVIDENCE_SCHEMA_VERSION,
        "bundle_count": len(bundles),
        "task_ids": sorted(task_ids),
        "task_kinds": sorted(task_kinds),
        "oracle_types": sorted(oracle_accumulators),
        "final_verdict_count": final_verdict_count,
        "final_passed_count": final_passed_count,
        "final_pass_rate": _rate(final_passed_count, final_verdict_count),
        "iteration_verdict_count": iteration_verdict_count,
        "iteration_passed_count": iteration_passed_count,
        "iteration_pass_rate": _rate(iteration_passed_count, iteration_verdict_count),
        "outcome_status_counts": dict(sorted(outcome_status_counts.items())),
        "oracle_stats": _finish_oracle_rows(oracle_accumulators),
        "source_evidence_digests": digests,
        "bundles": sorted(bundles, key=lambda item: item["evidence_digest"]),
        "reproduction_command": DEFAULT_REPRODUCTION_COMMAND,
    }


def _payload_entries(root: Path) -> list[dict[str, Any]]:
    if root.is_symlink():
        raise ValueError(f"dataset directory {root} must not be a symlink")
    if not root.is_dir():
        raise ValueError(f"dataset directory {root} does not exist or is not a directory")
    entries: list[dict[str, Any]] = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if (
            rel == "README.md"
            or rel in {".cache/huggingface", ".git"}
            or rel.startswith((".cache/huggingface/", ".git/"))
        ):
            continue
        if path.is_symlink():
            raise ValueError(f"dataset directory contains symlink {rel!r}, which is not supported")
        if path.is_file():
            entries.append(
                {
                    "path": rel,
                    "sha256": sha256_file(path),
                    "size_bytes": path.stat().st_size,
                }
            )
        elif not path.is_dir():
            raise ValueError(f"dataset directory contains non-regular file {rel!r}")
    return entries


def _provenance_integer_or_none(value: Any, field_name: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"dataset provenance {field_name} must be a non-negative integer")
    return value


def _provenance_strings_or_empty(value: Any, field_name: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise TypeError(f"dataset provenance {field_name} must be a list of strings")
    if any(not isinstance(item, str) or not item.strip() for item in value):
        raise ValueError(f"dataset provenance {field_name} must contain only non-empty strings")
    return sorted(set(value))


def _provenance_digests_or_empty(value: Any, field_name: str) -> list[str]:
    digests = _provenance_strings_or_empty(value, field_name)
    for digest in digests:
        if len(digest) != 64 or any(character not in "0123456789abcdef" for character in digest):
            raise ValueError(f"dataset provenance {field_name} must contain lowercase SHA-256 hex digests")
    return digests


def _finite_number(value: Any, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"loop evidence gate {field_name} must be a finite number")
    return float(value)


def _loop_gate_digest(value: Any, field_name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or len(value) != 64 or any(character not in "0123456789abcdef" for character in value):
        raise ValueError(f"loop evidence {field_name} must be a lowercase SHA-256 hex digest")
    return value


def inspect_loop_gate(dataset_dir: str | os.PathLike[str]) -> dict[str, Any] | None:
    """Extract the applied pass^k promotion gate from colocated loop evidence."""

    root = _dataset_root(dataset_dir)
    evidence_path = root / "loop-evidence.json"
    if not evidence_path.is_file():
        return None
    try:
        decoded = json.loads(evidence_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"loop-evidence.json is not valid UTF-8 JSON: {exc}") from exc
    if not isinstance(decoded, Mapping):
        raise TypeError("loop-evidence.json must contain a JSON object")
    if decoded.get("schema_version") != "lisa.loop-evidence/v1alpha1":
        raise ValueError("loop-evidence.json has an unsupported schema version")
    evaluation = decoded.get("evaluation")
    if not isinstance(evaluation, Mapping):
        raise TypeError("loop evidence evaluation must be a mapping")
    gate = evaluation.get("gate")
    if not isinstance(gate, Mapping):
        raise TypeError("loop evidence evaluation.gate must be a mapping")
    report = evaluation.get("report")
    details = report.get("details", {}) if isinstance(report, Mapping) else {}
    if not isinstance(details, Mapping):
        details = {}

    metric = gate.get("metric")
    if metric != "pass_at_k":
        raise ValueError("loop evidence gate metric must be pass_at_k")
    passed = gate.get("passed")
    if not isinstance(passed, bool):
        raise TypeError("loop evidence gate passed must be a bool")
    strict = gate.get("strict_improvement_required", True)
    if not isinstance(strict, bool):
        raise TypeError("loop evidence gate strict_improvement_required must be a bool")
    k = details.get("k")
    if k is not None and (isinstance(k, bool) or not isinstance(k, int) or k < 1):
        raise ValueError("loop evidence evaluation k must be a positive integer when present")

    digests = decoded.get("digests", {})
    if not isinstance(digests, Mapping):
        digests = {}
    return {
        "schema_version": decoded["schema_version"],
        "loop_evidence_digest": sha256_bytes(canonical_json(decoded, pretty=False).encode("utf-8")),
        "loop_evidence_file_sha256": sha256_file(evidence_path),
        "mode": decoded.get("mode"),
        "decision": decoded.get("decision"),
        "metric": metric,
        "k": k,
        "baseline": _finite_number(gate.get("baseline"), "baseline"),
        "candidate": _finite_number(gate.get("candidate"), "candidate"),
        "delta": _finite_number(gate.get("delta"), "delta"),
        "min_improvement": _finite_number(gate.get("min_improvement"), "min_improvement"),
        "strict_improvement_required": strict,
        "passed": passed,
        "eval_report_digest": _loop_gate_digest(digests.get("eval_report"), "eval_report digest"),
        "eval_suite_digest": _loop_gate_digest(digests.get("eval_suite"), "eval_suite digest"),
    }


def _dataset_root(dataset_dir: str | os.PathLike[str]) -> Path:
    if not isinstance(dataset_dir, (str, os.PathLike)):
        raise TypeError("dataset_dir must be a string or path")
    if isinstance(dataset_dir, str) and not dataset_dir.strip():
        raise ValueError("dataset_dir must not be empty")
    return Path(dataset_dir)


def inspect_dataset_payload(dataset_dir: str | os.PathLike[str]) -> dict[str, Any]:
    """Return publishable payload statistics, favoring LISA dataset metadata.

    ``README.md`` is excluded because ``push_dataset`` may replace it with the
    generated card.  The payload hash covers the files that carry data, not the
    presentation layer.
    """

    root = _dataset_root(dataset_dir)
    if not root.is_dir():
        raise ValueError(f"dataset directory {root} does not exist or is not a directory")
    entries = _payload_entries(root)
    stats: dict[str, Any] = {
        "file_count": len(entries),
        "total_bytes": sum(entry["size_bytes"] for entry in entries),
        "payload_sha256": hash_manifest(entries),
    }
    pass_k_gate = inspect_loop_gate(root)
    if pass_k_gate is not None:
        stats["pass_k_gate"] = pass_k_gate

    dataset_path = root / "dataset.json"
    if not dataset_path.is_file():
        return stats
    try:
        decoded = json.loads(dataset_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"dataset.json is not valid UTF-8 JSON: {exc}") from exc
    stats["dataset_digest"] = sha256_file(dataset_path)
    if not isinstance(decoded, Mapping):
        return stats

    schema_version = decoded.get("schema_version")
    if isinstance(schema_version, str) and schema_version.strip():
        stats["schema_version"] = schema_version
    examples = decoded.get("examples")
    if isinstance(examples, list):
        stats["example_count"] = len(examples)
        positive_count = 0
        correction_count = 0
        for example in examples:
            if isinstance(example, Mapping) and example.get("kind") == "positive":
                positive_count += 1
            elif isinstance(example, Mapping) and example.get("kind") == "correction":
                correction_count += 1
        stats["positive_count"] = positive_count
        stats["correction_count"] = correction_count

    provenance = decoded.get("provenance")
    if isinstance(provenance, Mapping):
        for key in ("example_count", "positive_count", "correction_count"):
            value = _provenance_integer_or_none(provenance.get(key), key)
            if value is not None:
                stats[key] = value
        train_task_ids = _provenance_strings_or_empty(provenance.get("train_task_ids"), "train_task_ids")
        if train_task_ids:
            stats["train_task_ids"] = train_task_ids
            stats["train_task_count"] = len(train_task_ids)
        source_evidence_digests = _provenance_digests_or_empty(
            provenance.get("source_evidence_digests"),
            "source_evidence_digests",
        )
        if source_evidence_digests:
            stats["source_evidence_digests"] = source_evidence_digests
    elif "train_task_count" not in stats and isinstance(examples, list):
        task_ids = sorted(
            {
                example["task_id"]
                for example in examples
                if isinstance(example, Mapping) and isinstance(example.get("task_id"), str) and example["task_id"].strip()
            }
        )
        if task_ids:
            stats["train_task_ids"] = task_ids
            stats["train_task_count"] = len(task_ids)
    return stats


def _validate_declared_lineage(dataset_stats: Mapping[str, Any], evidence_summary: Mapping[str, Any]) -> None:
    declared = set(dataset_stats.get("source_evidence_digests", []))
    if not declared:
        return
    attached = set(evidence_summary.get("source_evidence_digests", []))
    missing = sorted(declared - attached)
    unexpected = sorted(attached - declared)
    if missing or unexpected:
        details: list[str] = []
        if missing:
            details.append("missing bundles for dataset-declared digests: " + ", ".join(missing))
        if unexpected:
            details.append("attached bundles not declared by dataset provenance: " + ", ".join(unexpected))
        raise ValueError("evidence bundle digests do not match dataset provenance (" + "; ".join(details) + ")")


def push_dataset(
    dataset_dir: str | os.PathLike[str],
    repo_id: str,
    evidence_bundle_paths: Sequence[str | os.PathLike[str]] | str | os.PathLike[str] | None = None,
    private: bool = True,
    *,
    license: str = "apache-2.0",
    commit_message: str | None = None,
) -> dict[str, Any]:
    """Upload a dataset directory to the Hub, optionally embedding evidence lineage.

    When evidence bundles are supplied, ``README.md`` is regenerated as a Hugging
    Face dataset card.  The card carries oracle statistics, pass rates, canonical
    evidence digests, license metadata, and a machine-readable ``verification``
    YAML block.  When ``loop-evidence.json`` is colocated, its pass^k promotion
    gate and evidence digests are embedded as well.  If ``dataset.json`` declares
    LISA source-evidence digests, the attached bundle set must match them exactly
    before any upload is attempted.
    """

    hub = require_huggingface_hub()
    repo_id = validate_repo_id(repo_id)
    if not isinstance(private, bool):
        raise TypeError("private must be a bool")
    root = _dataset_root(dataset_dir)
    if not root.is_dir():
        raise ValueError(f"dataset directory {root} does not exist or is not a directory")

    dataset_stats = inspect_dataset_payload(root)
    if dataset_stats["file_count"] == 0:
        raise ValueError("dataset directory contains no publishable payload files")

    evidence_summary: dict[str, Any] | None = None
    card_path: Path | None = None
    if evidence_bundle_paths is not None:
        evidence_summary = summarize_evidence_bundles(evidence_bundle_paths)
        _validate_declared_lineage(dataset_stats, evidence_summary)
        card_stats = dict(dataset_stats)
        card_stats["pretty_name"] = repo_id
        card = build_card(card_stats, evidence_summary, license)
        card_path = root / "README.md"
        card_path.write_text(card, encoding="utf-8", newline="\n")

    create_result = hub.create_repo(
        repo_id=repo_id,
        repo_type="dataset",
        private=private,
        exist_ok=True,
    )
    message = commit_message or (
        "Publish LISA verifier-filtered dataset with evidence provenance"
        if evidence_summary is not None
        else "Publish LISA dataset"
    )
    upload_result = hub.upload_folder(
        folder_path=str(root),
        repo_id=repo_id,
        repo_type="dataset",
        commit_message=message,
    )
    repo_url = getattr(create_result, "url", None) or str(create_result)
    return {
        "schema_version": PUSH_RESULT_SCHEMA_VERSION,
        "repo_id": repo_id,
        "repo_type": "dataset",
        "private": private,
        "repo_url": repo_url,
        "commit": str(upload_result),
        "dataset_dir": str(root),
        "card_generated": card_path is not None,
        "card_path": str(card_path) if card_path is not None else None,
        "dataset": dataset_stats,
        "verification": evidence_summary,
    }
