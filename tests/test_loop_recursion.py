from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from lisa.hashing import sha256_file
from lisa.loop import LoopContaminationError, MockServingBackend, MockTrainingBackend
from lisa.loop.ports import EvalReport
from lisa.loop.recursion import run_recursive_loop
from lisa.loop.spine import canonical_digest
from lisa.models import PatchProposal
from lisa.patch import make_file_update_patch
from lisa.runner import run_task


class TwoStageDockerProvider:
    name = "test-loop-recursion-two-stage/v1"

    FINAL = """FROM python:3.12-slim
WORKDIR /app
RUN useradd --system --create-home app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
EXPOSE 8080
USER app
CMD [\"python\",\"app.py\"]
"""

    def propose(self, context) -> PatchProposal:
        current = context.read_file("Dockerfile")
        if "python:latest" in current:
            updated = current.replace("python:latest", "python:3.12-slim", 1)
            rationale = "stage one: pin only the base image"
        else:
            updated = self.FINAL
            rationale = "stage two: repair the remaining verifier failures"
        diff = make_file_update_patch("Dockerfile", current, updated)
        return PatchProposal(diff=diff, rationale=rationale, provider=self.name, cost_usd=0.0)


class ScriptedEvalBackend:
    """Eval backend double returning a scripted sequence of pass^k scores."""

    def __init__(self, scores: list[float]) -> None:
        self._scores = list(scores)
        self.calls = 0

    def evaluate(self, *, endpoint: str, suite_path: str, config) -> EvalReport:
        score = self._scores[self.calls]
        self.calls += 1
        baseline = float(config.get("baseline_scores", {}).get("pass_at_k", 0.0))
        passed = score - baseline > 0.0
        suite = Path(suite_path).name
        report_core = {
            "suite": suite,
            "scores": {"pass_at_k": score},
            "passed": passed,
            "sample_count": 1,
            "endpoint": endpoint,
            "call": self.calls,
        }
        return EvalReport(
            suite=suite,
            scores={"pass_at_k": score},
            passed=passed,
            sample_count=1,
            report_digest=canonical_digest(report_core),
            details={"backend": "scripted-eval/v1", "note": "scripted fixture scores, not model measurements"},
        )


def _training_evidence(fixture_suite: Path, tmp_path: Path) -> Path:
    output = run_task(
        fixture_suite / "dockerfile-latest-no-user",
        out_root=tmp_path / "runs",
        provider=TwoStageDockerProvider(),
    )
    assert output.status.value == "solved"
    return output.evidence_path


def _golden_suite(fixture_suite: Path, tmp_path: Path, task_names: tuple[str, ...] = ("dockerfile-add-cmd-missing",)) -> Path:
    golden_root = tmp_path / "golden-suite"
    golden_root.mkdir(exist_ok=True)
    for task_name in task_names:
        shutil.copytree(fixture_suite / task_name, golden_root / task_name)
    return golden_root


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_recursion_promotes_strictly_improving_rounds_until_cap(fixture_suite: Path, tmp_path: Path) -> None:
    evidence_path = _training_evidence(fixture_suite, tmp_path)
    golden = _golden_suite(fixture_suite, tmp_path)

    result = run_recursive_loop(
        evidence_paths=[evidence_path],
        golden_suite_path=golden,
        out_dir=tmp_path / "recursion",
        base_model="mock-base/v0",
        initial_baseline_pass_at_k=0.5,
        max_rounds=3,
        eval_backend=ScriptedEvalBackend([0.6, 0.7, 0.8]),
    )

    assert result.termination == "max_rounds"
    assert len(result.rounds) == 3
    assert all(record.decision == "promoted" for record in result.rounds)
    assert result.final_pass_at_k == pytest.approx(0.8)
    assert result.final_endpoint is not None
    # baseline threading: each round's baseline is the previous round's candidate
    assert result.rounds[1].baseline_pass_at_k == pytest.approx(0.6)
    assert result.rounds[2].baseline_pass_at_k == pytest.approx(0.7)
    # evidence chain: round N links to round N-1's evidence digest
    assert result.rounds[0].previous_round_digest is None
    assert result.rounds[1].previous_round_digest == result.rounds[0].evidence_digest
    assert result.rounds[2].previous_round_digest == result.rounds[1].evidence_digest
    for record in result.rounds:
        assert len(record.evidence_digest) == 64

    evidence = _load_json(result.evidence_path)
    assert evidence["schema_version"] == "lisa.recursion-evidence/v1alpha1"
    assert evidence["termination"] == "max_rounds"
    assert evidence["contamination_guard"]["per_round"] is True
    assert len(evidence["evidence_chain"]["round_digests"]) == 3
    assert result.evidence_digest == sha256_file(result.evidence_path)


def test_recursion_halts_when_gate_rejects(fixture_suite: Path, tmp_path: Path) -> None:
    evidence_path = _training_evidence(fixture_suite, tmp_path)
    golden = _golden_suite(fixture_suite, tmp_path)

    result = run_recursive_loop(
        evidence_paths=[evidence_path],
        golden_suite_path=golden,
        out_dir=tmp_path / "recursion",
        base_model="mock-base/v0",
        initial_baseline_pass_at_k=0.5,
        max_rounds=5,
        eval_backend=ScriptedEvalBackend([0.7, 0.65]),
    )

    assert result.termination == "gate_rejected"
    assert len(result.rounds) == 2
    assert result.rounds[0].decision == "promoted"
    assert result.rounds[1].decision == "discarded"
    # the regression can never become the incumbent: final score stays at round 0
    assert result.final_pass_at_k == pytest.approx(0.7)


def test_recursion_rejects_contaminated_golden_suite_in_round_one(fixture_suite: Path, tmp_path: Path) -> None:
    evidence_path = _training_evidence(fixture_suite, tmp_path)
    # golden suite includes the very task the training evidence came from
    golden = _golden_suite(fixture_suite, tmp_path, task_names=("dockerfile-add-cmd-missing", "dockerfile-latest-no-user"))

    with pytest.raises(LoopContaminationError):
        run_recursive_loop(
            evidence_paths=[evidence_path],
            golden_suite_path=golden,
            out_dir=tmp_path / "recursion",
            base_model="mock-base/v0",
            initial_baseline_pass_at_k=0.5,
            max_rounds=3,
            eval_backend=ScriptedEvalBackend([0.9, 0.95, 0.99]),
        )


def test_recursion_validates_inputs(fixture_suite: Path, tmp_path: Path) -> None:
    evidence_path = _training_evidence(fixture_suite, tmp_path)
    golden = _golden_suite(fixture_suite, tmp_path)

    with pytest.raises(ValueError, match="max_rounds"):
        run_recursive_loop(
            evidence_paths=[evidence_path],
            golden_suite_path=golden,
            out_dir=tmp_path / "r1",
            base_model="mock-base/v0",
            initial_baseline_pass_at_k=0.5,
            max_rounds=0,
        )
    with pytest.raises(ValueError, match="initial_baseline_pass_at_k"):
        run_recursive_loop(
            evidence_paths=[evidence_path],
            golden_suite_path=golden,
            out_dir=tmp_path / "r2",
            base_model="mock-base/v0",
            initial_baseline_pass_at_k=1.5,
            max_rounds=1,
        )
    with pytest.raises(ValueError, match="evidence_paths"):
        run_recursive_loop(
            evidence_paths=[],
            golden_suite_path=golden,
            out_dir=tmp_path / "r3",
            base_model="mock-base/v0",
            initial_baseline_pass_at_k=0.5,
            max_rounds=1,
        )
