"""Core data contracts for ``lisa.world_model``.

All learned models, planners, and independent physics verifiers communicate
through these typed, JSON-serializable records so every world-model experiment
produces machine-checkable, replayable evidence.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class CheckSeverity(str, Enum):
    PASS = "pass"
    WARN = "warn"
    FAIL = "fail"


@dataclass(frozen=True)
class SafetyEnvelope:
    """Hard physical and kinematic bounds enforced by the oracle."""

    max_torque: float = 6.0
    max_joint_angle_rad: float = 3.141592653589793
    max_joint_vel_rad_s: float = 12.0
    min_obstacle_clearance_m: float = 0.02


@dataclass(frozen=True)
class Obstacle:
    """Circular workspace obstacle in meters."""

    x: float
    y: float
    radius: float


@dataclass
class Episode:
    """Single trajectory recorded from the ground-truth physics simulator."""

    episode_id: int
    states: list[list[float]]   # shape [T+1, state_dim]
    actions: list[list[float]]  # shape [T, action_dim]
    dt: float

    @property
    def length(self) -> int:
        return len(self.actions)


@dataclass
class RolloutMetrics:
    """Open-loop rollout accuracy of a world model against the physics oracle."""

    model_name: str
    horizon: int
    one_step_rmse: float
    horizon_rmse: float
    ee_horizon_rmse_m: float
    per_step_rmse: list[float]


@dataclass
class PlanEpisodeResult:
    """Closed-loop planning execution graded by the ground-truth simulator."""

    planner_name: str
    model_name: str
    target_xy: tuple[float, float]
    final_ee_xy: tuple[float, float]
    final_error_m: float
    min_obstacle_clearance_m: float
    collision_count: int
    joint_limit_violations: int
    solved: bool
    ee_trajectory: list[tuple[float, float]] = field(default_factory=list)


@dataclass
class OracleCheck:
    """Single deterministic verification check over world-model behavior."""

    check_id: str
    severity: CheckSeverity
    measured: dict[str, float]
    expected: str
    diagnosis: str

    @property
    def passed(self) -> bool:
        return self.severity in (CheckSeverity.PASS, CheckSeverity.WARN)


@dataclass
class WorldModelVerdict:
    """Machine-checkable verdict produced by the independent physics oracle."""

    task_id: str
    model_name: str
    solved: bool
    score: float
    checks: list[OracleCheck]
    metrics: dict[str, float] = field(default_factory=dict)

    def to_json(self) -> str:
        def _ser(obj: Any) -> Any:
            if isinstance(obj, Enum):
                return obj.value
            if hasattr(obj, "__dataclass_fields__"):
                return asdict(obj)
            raise TypeError(f"not serializable: {type(obj)}")

        return json.dumps(asdict(self), default=_ser, indent=2)
