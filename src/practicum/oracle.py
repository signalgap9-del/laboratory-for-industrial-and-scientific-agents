"""Generated oracle evidence pages from deterministic fixture runs."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .providers.mock import MockRepairProvider
from .replay import replay_bundle
from .runner import run_suite


@dataclass(frozen=True)
class OracleOutput:
    page_path: Path
    task_count: int
    numeric_check_count: int
    replay_failure_count: int
    oracle_passed: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "practicum.oracle/v1alpha1",
            "page_path": str(self.page_path),
            "task_count": self.task_count,
            "numeric_check_count": self.numeric_check_count,
            "replay_failure_count": self.replay_failure_count,
            "oracle_passed": self.oracle_passed,
        }


def _cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", "<br>")


def _number(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, (int, float)):
        return format(value, ".12g")
    return str(value)


def _numeric_rows(task_id: str, evidence: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    verification = evidence.get("verification") or {}
    for check in verification.get("checks", []):
        numeric = (check.get("evidence") or {}).get("numeric_comparison")
        if not isinstance(numeric, dict):
            continue
        fixture = numeric.get("regression_fixture") or {}
        rows.append(
            {
                "task_id": task_id,
                "check_id": check.get("id"),
                "reference": numeric.get("reference"),
                "tolerance": numeric.get("tolerance"),
                "observed": fixture.get("value"),
                "absolute_error": numeric.get("best_absolute_error"),
                "regression_band": fixture.get("band"),
                "tolerance_reason": numeric.get("tolerance_reason"),
                "band_reason": fixture.get("band_reason"),
                "passed": check.get("passed"),
            }
        )
    return rows


def render_oracle_page(
    task_rows: list[dict[str, Any]],
    numeric_rows: list[dict[str, Any]],
    *,
    suite_path: str,
) -> str:
    lines = [
        "# Practicum oracle evidence",
        "",
        "This is generated verification evidence from deterministic fixture runs. Regenerate it with `practicum oracle` after verifier or fixture changes.",
        "",
        "This page is fixture regression evidence from the deterministic mock provider. It records independent verifier decisions and replay integrity for the fixture suite.",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Suite | `{_cell(suite_path)}` |",
        f"| Tasks | {len(task_rows)} |",
        f"| Solved | {sum(1 for row in task_rows if row['status'] == 'solved')} |",
        f"| Replay failures | {sum(1 for row in task_rows if not row['replay_passed'])} |",
        f"| Numeric oracle checks | {len(numeric_rows)} |",
        "",
        "## Fixture outcomes",
        "",
        "| Task | Kind | Status | Iterations | Required checks | Replay |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for row in task_rows:
        lines.append(
            f"| `{_cell(row['task_id'])}` | `{_cell(row['kind'])}` | `{row['status']}` | "
            f"{row['iterations']} | {row['passed_checks']}/{row['required_checks']} | "
            f"{'PASS' if row['replay_passed'] else 'FAIL'} |"
        )
    lines.extend(
        [
            "",
            "## Numeric oracle evidence",
            "",
            "| Task | Check | Reference | Tolerance | Tolerance reason | Observed | Abs error | Regression band | Band reason | Result |",
            "|---|---|---:|---:|---|---:|---:|---:|---|---:|",
        ]
    )
    for row in numeric_rows:
        lines.append(
            f"| `{_cell(row['task_id'])}` | `{_cell(row['check_id'])}` | {_number(row['reference'])} | "
            f"{_number(row['tolerance'])} | {_cell(row['tolerance_reason'])} | {_number(row['observed'])} | "
            f"{_number(row['absolute_error'])} | {_number(row['regression_band'])} | {_cell(row['band_reason'])} | "
            f"{'PASS' if row['passed'] else 'FAIL'} |"
        )
    lines.extend(
        [
            "",
            "Numeric rows carry the reference value, absolute tolerance, tolerance reason, best observed value, best absolute error, frozen regression band, and band reason. A regression band is a deterministic re-verification drift detector; engineering tolerance remains the task-level conformance boundary.",
            "",
        ]
    )
    return "\n".join(lines)


def generate_oracle_page(suite_path: str | Path, *, work_root: str | Path, page_path: str | Path) -> OracleOutput:
    suite_path = Path(suite_path)
    work_root = Path(work_root)
    page_path = Path(page_path)
    suite = run_suite(suite_path, out_root=work_root / "runs", provider=MockRepairProvider())

    task_rows: list[dict[str, Any]] = []
    numeric_rows: list[dict[str, Any]] = []
    replay_failure_count = 0
    for result in suite.results:
        evidence = json.loads(result.evidence_path.read_text(encoding="utf-8"))
        verification = evidence.get("verification") or {}
        replay = replay_bundle(result.run_dir, out_dir=work_root / "replays" / result.task_id)
        if not replay.replay_passed:
            replay_failure_count += 1
        task_rows.append(
            {
                "task_id": result.task_id,
                "kind": evidence.get("task", {}).get("kind"),
                "status": result.status.value,
                "iterations": len(result.iterations),
                "passed_checks": verification.get("passed_checks", 0),
                "required_checks": verification.get("required_checks", 0),
                "replay_passed": replay.replay_passed,
            }
        )
        numeric_rows.extend(_numeric_rows(result.task_id, evidence))

    page_path.parent.mkdir(parents=True, exist_ok=True)
    page_path.write_text(
        render_oracle_page(task_rows, numeric_rows, suite_path=suite_path.as_posix()),
        encoding="utf-8",
        newline="\n",
    )
    oracle_passed = suite.all_solved and replay_failure_count == 0
    return OracleOutput(
        page_path=page_path,
        task_count=len(task_rows),
        numeric_check_count=len(numeric_rows),
        replay_failure_count=replay_failure_count,
        oracle_passed=oracle_passed,
    )
