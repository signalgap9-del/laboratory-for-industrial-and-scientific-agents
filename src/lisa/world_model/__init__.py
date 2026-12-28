"""LISA World Model & Deterministic Physics Oracle package.

Provides a self-contained, reproducible benchmark pairing:
  - an exact RK4 Lagrangian 2-DOF manipulator simulator as the physics oracle,
  - episode-grouped anti-leakage trajectory collection,
  - PyTorch latent dynamics world models (1-step vs multi-step consistency),
  - receding-horizon CEM-MPC planning with hard safety envelopes, and
  - machine-checkable JSON verdicts + SVG evaluation figures.
"""

from .dataset import (
    DatasetSplit,
    collect_episodes,
    decode_state,
    encode_state,
    split_episodes,
)
from .models import LatentWorldModel, TrainConfig, TrainHistory, train_world_model
from .physics import PlanarArmConfig, PlanarArmOracle
from .planner import CEMConfig, OracleBatchAdapter, plan_cem_step, run_closed_loop_plan
from .types import (
    CheckSeverity,
    Episode,
    Obstacle,
    OracleCheck,
    PlanEpisodeResult,
    RolloutMetrics,
    SafetyEnvelope,
    WorldModelVerdict,
)
from .verify import (
    evaluate_rollout,
    grade_world_model,
    run_benchmark,
    verify_energy_conservation,
)

__all__ = [
    "CEMConfig",
    "CheckSeverity",
    "DatasetSplit",
    "Episode",
    "LatentWorldModel",
    "Obstacle",
    "OracleBatchAdapter",
    "OracleCheck",
    "PlanEpisodeResult",
    "PlanarArmConfig",
    "PlanarArmOracle",
    "RolloutMetrics",
    "SafetyEnvelope",
    "TrainConfig",
    "TrainHistory",
    "WorldModelVerdict",
    "collect_episodes",
    "decode_state",
    "encode_state",
    "evaluate_rollout",
    "grade_world_model",
    "plan_cem_step",
    "run_benchmark",
    "run_closed_loop_plan",
    "split_episodes",
    "train_world_model",
    "verify_energy_conservation",
]
