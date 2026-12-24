"""Recursive self-improvement driver: multi-round iteration with gate-controlled termination.

The single-round training loop (pipeline.run_training_loop) is a fine-tuning
pipeline. The recursion is what makes it a self-improvement loop: a promoted
checkpoint becomes the incumbent baseline of the next round, fresh failure
evidence is collected against the incumbent, and the loop iterates.

Termination is controlled by the regression gate, not by optimism:

- a round that discards its candidate ends the recursion ("gate_rejected") —
  the system stops when it stops improving, and it can never promote a
  regression because the single-round gate requires strict improvement
- max_rounds is a hard cap — no unbounded self-modification, ever

Because the gate demands strict improvement of a score bounded above by 1.0,
non-termination is impossible by construction: a strictly increasing sequence
in [0, 1] either hits the cap or is interrupted by a rejecting round.

Every round re-runs the train/eval contamination check inside
run_training_loop — disjointness enforcement is per-round, not once-only.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from lisa.evidence import write_json
from lisa.hashing import sha256_file
from lisa.loop.pipeline import run_training_loop
from lisa.loop.ports import EvalBackend, ServingBackend, TrainingBackend

RECURSION_EVIDENCE_SCHEMA_VERSION = "lisa.recursion-evidence/v1alpha1"

# Callable receiving (round_index, incumbent_endpoint) and returning evidence
# bundle paths for the next round. When absent, the initial evidence is
# reused — documented as a contract-level offline demonstration, not a real
# model improvement signal.
EvidenceCollector = Callable[[int, str | None], Sequence[str | Path]]


@dataclass(frozen=True)
class RoundRecord:
    round_index: int
    decision: str
    baseline_pass_at_k: float
    candidate_pass_at_k: float
    evidence_digest: str
    previous_round_digest: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "round_index": self.round_index,
            "decision": self.decision,
            "baseline_pass_at_k": self.baseline_pass_at_k,
            "candidate_pass_at_k": self.candidate_pass_at_k,
            "evidence_digest": self.evidence_digest,
            "previous_round_digest": self.previous_round_digest,
        }


@dataclass(frozen=True)
class RecursionResult:
    rounds: tuple[RoundRecord, ...]
    termination: str
    final_endpoint: str | None
    final_pass_at_k: float
    evidence_path: Path
    evidence_digest: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "rounds": [record.to_dict() for record in self.rounds],
            "termination": self.termination,
            "final_endpoint": self.final_endpoint,
            "final_pass_at_k": self.final_pass_at_k,
            "evidence_path": str(self.evidence_path),
            "evidence_digest": self.evidence_digest,
        }


def _pass_at_k_from(report: Any) -> float:
    value = report.scores.get("pass_at_k")
    if value is None:
        raise ValueError("eval report is missing the pass_at_k score")
    return float(value)


def run_recursive_loop(
    *,
    evidence_paths: Sequence[str | Path],
    golden_suite_path: str | Path,
    out_dir: str | Path,
    base_model: str,
    initial_baseline_pass_at_k: float,
    max_rounds: int = 5,
    min_improvement: float = 0.0,
    evidence_collector: EvidenceCollector | None = None,
    training_backend: TrainingBackend | None = None,
    eval_backend: EvalBackend | None = None,
    serving_backend: ServingBackend | None = None,
    training_config: Mapping[str, Any] | None = None,
    eval_config: Mapping[str, Any] | None = None,
    serving_config: Mapping[str, Any] | None = None,
) -> RecursionResult:
    """Iterate the single-round training loop until the gate halts it or the cap binds.

    Offline-first: with default mock backends this exercises control-plane
    wiring only; mock scores are fixtures, never evidence of model intelligence.
    """
    if not isinstance(max_rounds, int) or max_rounds < 1:
        raise ValueError("max_rounds must be a positive integer")
    baseline = float(initial_baseline_pass_at_k)
    if not 0.0 <= baseline <= 1.0:
        raise ValueError("initial_baseline_pass_at_k must lie in [0, 1]")
    if min_improvement < 0:
        raise ValueError("min_improvement must be non-negative")
    if not evidence_paths:
        raise ValueError("evidence_paths must be non-empty")

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    initial_evidence = [str(path) for path in evidence_paths]
    rounds: list[RoundRecord] = []
    incumbent_endpoint: str | None = None
    incumbent_model = base_model
    termination = "max_rounds"
    previous_digest: str | None = None

    for round_index in range(max_rounds):
        if round_index == 0 or evidence_collector is None:
            round_evidence = initial_evidence
        else:
            round_evidence = [str(p) for p in evidence_collector(round_index, incumbent_endpoint)]
            if not round_evidence:
                round_evidence = initial_evidence

        result = run_training_loop(
            evidence_paths=round_evidence,
            golden_suite_path=golden_suite_path,
            out_dir=out / f"round-{round_index}",
            base_model=incumbent_model,
            baseline_scores={"pass_at_k": baseline},
            min_improvement=min_improvement,
            training_backend=training_backend,
            eval_backend=eval_backend,
            serving_backend=serving_backend,
            training_config=training_config,
            eval_config=eval_config,
            serving_config=serving_config,
        )
        candidate = _pass_at_k_from(result.eval_report)
        record = RoundRecord(
            round_index=round_index,
            decision=result.decision,
            baseline_pass_at_k=baseline,
            candidate_pass_at_k=candidate,
            evidence_digest=result.evidence_digest,
            previous_round_digest=previous_digest,
        )
        rounds.append(record)
        previous_digest = result.evidence_digest

        if result.decision == "promoted":
            baseline = candidate
            incumbent_endpoint = result.endpoint
            incumbent_model = f"{base_model}@round{round_index}"
        else:
            termination = "gate_rejected"
            break

    final_pass_at_k = baseline
    evidence = {
        "schema_version": RECURSION_EVIDENCE_SCHEMA_VERSION,
        "base_model": base_model,
        "rounds": [record.to_dict() for record in rounds],
        "termination": termination,
        "termination_conditions": {
            "gate_rejected": "a round discarded its candidate; recursion halts because strict improvement stopped",
            "max_rounds": "hard cap reached; unbounded self-modification is not permitted",
        },
        "final_endpoint": incumbent_endpoint,
        "final_pass_at_k": final_pass_at_k,
        "gate": {
            "metric": "pass_at_k",
            "strict_improvement_required": True,
            "min_improvement": float(min_improvement),
            "bounded_score_guarantees_termination": True,
        },
        "contamination_guard": {
            "enforced": True,
            "granularity": "task_id",
            "per_round": True,
        },
        "evidence_chain": {
            "linked": True,
            "round_digests": [record.evidence_digest for record in rounds],
        },
        "notes": [
            "recursion driver exercises control-plane wiring; with mock backends scores are fixtures",
            "fresh evidence per round requires a real evidence_collector; offline default reuses initial evidence",
        ],
    }
    evidence_path = out / "recursion-evidence.json"
    write_json(evidence_path, evidence)
    evidence_digest = sha256_file(evidence_path)

    return RecursionResult(
        rounds=tuple(rounds),
        termination=termination,
        final_endpoint=incumbent_endpoint,
        final_pass_at_k=final_pass_at_k,
        evidence_path=evidence_path,
        evidence_digest=evidence_digest,
    )
