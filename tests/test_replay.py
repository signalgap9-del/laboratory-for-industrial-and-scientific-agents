from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from practicum.replay import replay_bundle
from practicum.runner import run_task


def _verification_with_numeric_fixture(value: float) -> dict[str, Any]:
    return {
        "checks": [
            {
                "id": "numeric.example",
                "evidence": {
                    "numeric_comparison": {
                        "reference": 10,
                        "tolerance": 0,
                        "tolerance_reason": "exact test reference",
                        "comparison": "abs(observed - reference) <= tolerance",
                        "regression_fixture": {
                            "value": value,
                            "band": 1e-8,
                            "band_reason": "test band",
                            "selection": "best_absolute_error",
                        },
                    }
                },
            }
        ]
    }


def test_replay_reverifies_bundle_without_provider(fixture_suite: Path, tmp_path: Path) -> None:
    output = run_task(fixture_suite / "dockerfile-add-cmd-missing", out_root=tmp_path)
    replay = replay_bundle(output.run_dir, out_dir=tmp_path / "replay-out")

    assert replay.replay_passed
    assert replay.original_status == "solved"
    assert replay.reverified_status == "solved"
    assert replay.replay_json_path.is_file()
    decoded = json.loads(replay.replay_json_path.read_text(encoding="utf-8"))
    assert decoded["solver_invoked"] is False
    assert decoded["provider_invoked"] is False
    assert decoded["checks"]["artifact_integrity"]["passed"] is True
    assert decoded["checks"]["input_hash"]["passed"] is True


def test_replay_detects_final_artifact_tampering(fixture_suite: Path, tmp_path: Path) -> None:
    output = run_task(fixture_suite / "dockerfile-add-cmd-missing", out_root=tmp_path)
    final_file = output.run_dir / "artifacts" / "final" / "Dockerfile"
    final_file.write_text("FROM scratch\n", encoding="utf-8", newline="\n")

    replay = replay_bundle(output.run_dir, out_dir=tmp_path / "replay-out")

    assert not replay.replay_passed
    decoded = json.loads(replay.replay_json_path.read_text(encoding="utf-8"))
    assert decoded["checks"]["artifact_integrity"]["passed"] is False


def test_replay_detects_undeclared_extra_artifact(fixture_suite: Path, tmp_path: Path) -> None:
    output = run_task(fixture_suite / "dockerfile-add-cmd-missing", out_root=tmp_path)
    extra = output.run_dir / "artifacts" / "final" / "unexpected.txt"
    extra.write_text("tamper\n", encoding="utf-8")

    replay = replay_bundle(output.run_dir, out_dir=tmp_path / "replay-out")

    assert not replay.replay_passed
    decoded = json.loads(replay.replay_json_path.read_text(encoding="utf-8"))
    artifact_check = decoded["checks"]["artifact_integrity"]
    assert artifact_check["passed"] is False
    assert any("not declared" in failure["reason"] for failure in artifact_check["failures"])


def test_numeric_regression_bands_accept_drift_inside_band() -> None:
    from practicum.replay import compare_numeric_regression_bands

    result = compare_numeric_regression_bands(
        _verification_with_numeric_fixture(10.0),
        _verification_with_numeric_fixture(10.0 + 5e-9),
    )

    assert result["passed"] is True
    assert result["checked_count"] == 1
    assert result["failures"] == []


def test_numeric_regression_bands_reject_drift_outside_band() -> None:
    from practicum.replay import compare_numeric_regression_bands

    result = compare_numeric_regression_bands(
        _verification_with_numeric_fixture(10.0),
        _verification_with_numeric_fixture(10.0 + 2e-8),
    )

    assert result["passed"] is False
    assert result["checked_count"] == 1
    assert result["failures"][0]["check_id"] == "numeric.example"
    assert result["failures"][0]["absolute_drift"] > 1e-8


def test_numeric_regression_bands_reject_missing_reverified_fixture() -> None:
    from practicum.replay import compare_numeric_regression_bands

    result = compare_numeric_regression_bands(_verification_with_numeric_fixture(10.0), {"checks": []})

    assert result["passed"] is False
    assert result["checked_count"] == 1
    assert "missing" in result["failures"][0]["reason"]


def test_replay_includes_numeric_regression_band_check(fixture_suite: Path, tmp_path: Path) -> None:
    output = run_task(fixture_suite / "gha-missing-timeout-permissions", out_root=tmp_path)
    replay = replay_bundle(output.run_dir, out_dir=tmp_path / "replay-out")

    assert replay.replay_passed
    decoded = json.loads(replay.replay_json_path.read_text(encoding="utf-8"))
    regression_check = decoded["checks"]["numeric_regression_bands"]
    assert regression_check["passed"] is True
    assert regression_check["checked_count"] == 1
