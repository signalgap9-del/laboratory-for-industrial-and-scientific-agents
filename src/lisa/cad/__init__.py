"""lisa.cad — CAD verification oracle (absorbed from the lisa.cad project).

Coding agents are production-viable because compilers and tests provide
machine-checkable feedback. Physical engineering lacks such an oracle.
lisa.cad closes that gap: geometric verification of agent-generated CAD
assemblies, emitting structured verdicts consumable by agent harnesses,
RLVR reward pipelines, and CI gates.
"""

from .harness import evaluate_source, format_feedback, run_agent_loop
from .reward import RewardConfig, compute_reward
from .types import (
    Constraint,
    ConstraintKind,
    ConstraintResult,
    Severity,
    Tolerance,
    Verdict,
)

__version__ = "0.1.0"

__all__ = [
    "Constraint",
    "ConstraintKind",
    "ConstraintResult",
    "RewardConfig",
    "Severity",
    "Tolerance",
    "Verdict",
    "compute_reward",
    "evaluate_source",
    "format_feedback",
    "run_agent_loop",
]
