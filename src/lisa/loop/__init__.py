"""Training-loop extension: narrow backend ports and offline-first mocks."""

from lisa.errors import LoopContaminationError
from lisa.loop.mocks import (
    MockEvalBackend,
    MockSandboxBackend,
    MockServingBackend,
    MockTrainingBackend,
)
from lisa.loop.pipeline import (
    CollectedLoopInputs,
    DatasetBuild,
    TrainingLoopResult,
    assert_train_eval_disjoint,
    build_post_training_dataset,
    collect_loop_inputs,
    eval_provenance_for_suite,
    run_training_loop,
)
from lisa.loop.recursion import (
    RecursionResult,
    RoundRecord,
    run_recursive_loop,
)
from lisa.loop.ports import (
    CheckpointRef,
    EvalBackend,
    EvalReport,
    ExecResult,
    SandboxBackend,
    ServingBackend,
    TrainingBackend,
)
from lisa.loop.spine import (
    DatasetProvenance,
    EvalProvenance,
    FailureRecord,
    SolverTrace,
    TrainingExample,
)

__all__ = [
    "CheckpointRef",
    "CollectedLoopInputs",
    "DatasetBuild",
    "DatasetProvenance",
    "EvalBackend",
    "EvalProvenance",
    "EvalReport",
    "ExecResult",
    "FailureRecord",
    "LoopContaminationError",
    "MockEvalBackend",
    "MockSandboxBackend",
    "MockServingBackend",
    "MockTrainingBackend",
    "RecursionResult",
    "RoundRecord",
    "run_recursive_loop",
    "SandboxBackend",
    "ServingBackend",
    "SolverTrace",
    "TrainingBackend",
    "TrainingExample",
    "TrainingLoopResult",
    "assert_train_eval_disjoint",
    "build_post_training_dataset",
    "collect_loop_inputs",
    "eval_provenance_for_suite",
    "run_training_loop",
]
