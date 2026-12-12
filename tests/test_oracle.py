from __future__ import annotations

import json
import shutil
from pathlib import Path

import jsonschema

from practicum.oracle import generate_oracle_page


def _single_task_suite(fixture_suite: Path, tmp_path: Path) -> Path:
    suite = tmp_path / "suite"
    suite.mkdir()
    shutil.copytree(fixture_suite / "gha-missing-timeout-permissions", suite / "gha-missing-timeout-permissions")
    return suite


def test_oracle_generation_writes_deterministic_numeric_evidence_page(fixture_suite: Path, tmp_path: Path) -> None:
    suite = _single_task_suite(fixture_suite, tmp_path)
    page_path = tmp_path / "oracle.md"

    output = generate_oracle_page(suite, work_root=tmp_path / "work", page_path=page_path)

    assert output.oracle_passed
    schema = json.loads((Path(__file__).parents[1] / "schemas" / "oracle-result.schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(output.to_dict(), schema)
    assert output.task_count == 1
    assert output.numeric_check_count == 1
    assert output.replay_failure_count == 0
    text = page_path.read_text(encoding="utf-8")
    assert "generated verification evidence" in text
    assert "gha-missing-timeout-permissions" in text
    assert "gha.test-timeout" in text
    assert "Reference" in text
    assert "Regression band" in text
    assert "Tolerance reason" in text
    assert "Band reason" in text

    second = generate_oracle_page(suite, work_root=tmp_path / "work-second", page_path=page_path)
    assert second.oracle_passed
    assert page_path.read_text(encoding="utf-8") == text
