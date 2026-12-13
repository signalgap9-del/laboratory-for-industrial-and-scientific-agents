"""Real backend adapters for the training loop.

These adapters orchestrate external processes (vllm serve, TRL training
scripts) and talk to OpenAI-compatible endpoints using only the standard
library.  Heavy ML dependencies never enter the core package: training and
serving run as subprocesses whose own environments carry torch/vllm/trl.
"""

from lisa.loop.backends.eval_openai import OpenAISuiteEvalBackend
from lisa.loop.backends.subprocess_training import SubprocessTrainingBackend
from lisa.loop.backends.vllm_serving import VLLMServingBackend

__all__ = [
    "OpenAISuiteEvalBackend",
    "SubprocessTrainingBackend",
    "VLLMServingBackend",
]
