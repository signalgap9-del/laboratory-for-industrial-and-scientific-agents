"""Model Predictive Control (CEM & MPPI) inside a learned world model or oracle.

Plans action sequences strictly inside the candidate dynamics model with
hard torque clamping and obstacle-clearance penalties, then executes only the
first action in a receding-horizon loop on the ground-truth physics oracle.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np

from .physics import PlanarArmOracle
from .types import PlanEpisodeResult


class BatchPredictor(Protocol):
    def predict_batch_raw_rollout(self, raw_state: np.ndarray, action_seqs: np.ndarray) -> np.ndarray: ...


class OracleBatchAdapter:
    """Wraps the ground-truth RK4 simulator as an upper-bound planner baseline."""

    def __init__(self, oracle: PlanarArmOracle) -> None:
        self.oracle = oracle

    def predict_batch_raw_rollout(self, raw_state: np.ndarray, action_seqs: np.ndarray) -> np.ndarray:
        n, h, _ = action_seqs.shape
        out = np.zeros((n, h, 4), dtype=np.float64)
        for i in range(n):
            out[i] = self.oracle.rollout(raw_state, action_seqs[i])[1:]
        return out


@dataclass(frozen=True)
class CEMConfig:
    horizon: int = 12
    n_samples: int = 96
    n_elites: int = 16
    n_iters: int = 4
    init_std: float = 3.2
    min_std: float = 0.25
    obstacle_penalty: float = 40.0
    vel_penalty: float = 0.015
    torque_penalty: float = 0.002


def _batch_ee_and_clearance(
    states: np.ndarray, oracle: PlanarArmOracle
) -> tuple[np.ndarray, np.ndarray]:
    """Vectorized end-effector [N, H, 2] and minimum obstacle clearance [N, H]."""
    q1 = states[:, :, 0]
    q2 = states[:, :, 1]
    l1, l2 = oracle.cfg.l1, oracle.cfg.l2
    x1 = l1 * np.cos(q1)
    y1 = l1 * np.sin(q1)
    x2 = x1 + l2 * np.cos(q1 + q2)
    y2 = y1 + l2 * np.sin(q1 + q2)
    ee = np.stack([x2, y2], axis=-1)

    if not oracle.obstacles:
        return ee, np.full(states.shape[:2], np.inf, dtype=np.float64)

    min_clear = np.full(states.shape[:2], np.inf, dtype=np.float64)
    # Check elbow, midpoint of link 2, and end-effector for fast vectorized clearance
    xm = 0.5 * (x1 + x2)
    ym = 0.5 * (y1 + y2)
    for obs in oracle.obstacles:
        d_elbow = np.hypot(x1 - obs.x, y1 - obs.y) - obs.radius
        d_mid = np.hypot(xm - obs.x, ym - obs.y) - obs.radius
        d_ee = np.hypot(x2 - obs.x, y2 - obs.y) - obs.radius
        min_clear = np.minimum(min_clear, np.minimum(d_elbow, np.minimum(d_mid, d_ee)))
    return ee, min_clear


def plan_cem_step(
    state: np.ndarray,
    target_xy: np.ndarray,
    predictor: BatchPredictor,
    oracle: PlanarArmOracle,
    cfg: CEMConfig,
    rng: np.random.Generator,
    warm_mean: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Return (first_action [2], updated_mean [H, 2]) via Cross-Entropy Method."""
    max_tau = oracle.envelope.max_torque
    mean = np.zeros((cfg.horizon, 2), dtype=np.float64) if warm_mean is None else warm_mean.copy()
    std = np.full((cfg.horizon, 2), cfg.init_std, dtype=np.float64)
    margin = oracle.envelope.min_obstacle_clearance_m

    for _ in range(cfg.n_iters):
        samples = rng.normal(mean[None, :, :], std[None, :, :], size=(cfg.n_samples, cfg.horizon, 2))
        samples = np.clip(samples, -max_tau, max_tau)
        pred_states = predictor.predict_batch_raw_rollout(state, samples)
        ee, clearance = _batch_ee_and_clearance(pred_states, oracle)

        dist = np.linalg.norm(ee - target_xy[None, None, :], axis=-1)
        # Weight terminal pose strongly + integrated path tracking
        cost = dist.mean(axis=1) + 2.5 * dist[:, -1]
        vel_cost = cfg.vel_penalty * np.mean(pred_states[:, :, 2:] ** 2, axis=(1, 2))
        u_cost = cfg.torque_penalty * np.mean(samples**2, axis=(1, 2))
        obs_viol = np.maximum(0.0, margin - clearance)
        obs_cost = cfg.obstacle_penalty * np.sum(obs_viol, axis=1)
        total_cost = cost + vel_cost + u_cost + obs_cost

        elite_idx = np.argsort(total_cost)[: cfg.n_elites]
        elites = samples[elite_idx]
        mean = 0.7 * elites.mean(axis=0) + 0.3 * mean
        std = np.maximum(elites.std(axis=0), cfg.min_std)

    next_warm = np.vstack([mean[1:], mean[-1:]])
    return np.clip(mean[0], -max_tau, max_tau), next_warm


def run_closed_loop_plan(
    oracle: PlanarArmOracle,
    initial_state: np.ndarray,
    target_xy: tuple[float, float],
    predictor: BatchPredictor | None,
    model_name: str,
    steps: int = 45,
    goal_tol_m: float = 0.08,
    cem_cfg: CEMConfig | None = None,
    seed: int = 0,
) -> PlanEpisodeResult:
    """Execute receding-horizon planning (or random baseline if predictor is None)."""
    cfg = cem_cfg or CEMConfig()
    rng = np.random.default_rng(seed)
    target = np.array(target_xy, dtype=np.float64)
    s = np.asarray(initial_state, dtype=np.float64).copy()

    ee0 = oracle.end_effector_xy(s)
    ee_traj: list[tuple[float, float]] = [(float(ee0[0]), float(ee0[1]))]
    min_clear = oracle.min_obstacle_clearance(s)
    collisions = 0
    joint_viols = 0
    warm: np.ndarray | None = None

    for _ in range(steps):
        if predictor is None:
            u = rng.uniform(-oracle.envelope.max_torque, oracle.envelope.max_torque, size=2)
        else:
            u, warm = plan_cem_step(s, target, predictor, oracle, cfg, rng, warm_mean=warm)
        s = oracle.step(s, u)
        ee = oracle.end_effector_xy(s)
        ee_traj.append((float(ee[0]), float(ee[1])))
        c = oracle.min_obstacle_clearance(s)
        min_clear = min(min_clear, c)
        if c < 0.0:
            collisions += 1
        if not oracle.check_joint_limits(s):
            joint_viols += 1

    final_ee = oracle.end_effector_xy(s)
    final_err = float(np.linalg.norm(final_ee - target))
    solved = (final_err <= goal_tol_m) and (collisions == 0) and (joint_viols == 0)
    planner_name = "random" if predictor is None else "cem-mpc"

    return PlanEpisodeResult(
        planner_name=planner_name,
        model_name=model_name,
        target_xy=target_xy,
        final_ee_xy=(float(final_ee[0]), float(final_ee[1])),
        final_error_m=final_err,
        min_obstacle_clearance_m=float(min_clear),
        collision_count=collisions,
        joint_limit_violations=joint_viols,
        solved=solved,
        ee_trajectory=ee_traj,
    )
