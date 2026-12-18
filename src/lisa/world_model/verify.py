"""Independent Physics Oracle Verifier & Benchmark Harness for World Models.

Evaluates any candidate learned world model against the deterministic RK4
physics simulator across:
  1. Integrator self-check (analytical energy conservation in conservative mode)
  2. Multi-step open-loop rollout accuracy (1-step vs H-step state & EE RMSE)
  3. Closed-loop MPC planning success rate, goal accuracy, and safety compliance
  4. Reproducible JSON verdicts + publication-ready SVG benchmark plot.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from .dataset import DatasetSplit, collect_episodes, split_episodes
from .models import LatentWorldModel, TrainConfig, train_world_model
from .physics import PlanarArmConfig, PlanarArmOracle
from .planner import CEMConfig, OracleBatchAdapter, run_closed_loop_plan
from .types import (
    CheckSeverity,
    Obstacle,
    OracleCheck,
    PlanEpisodeResult,
    RolloutMetrics,
    SafetyEnvelope,
    WorldModelVerdict,
)


def _angle_diff(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.arctan2(np.sin(a - b), np.cos(a - b))


def evaluate_rollout(
    model: LatentWorldModel,
    oracle: PlanarArmOracle,
    split: DatasetSplit,
    horizon: int = 20,
    model_name: str = "latent-wm",
) -> RolloutMetrics:
    """Measure open-loop rollout drift on held-out test episodes."""
    step_sq_errs = np.zeros(horizon, dtype=np.float64)
    ee_sq_errs = np.zeros(horizon, dtype=np.float64)
    count = 0

    for ep in split.test:
        if ep.length < horizon:
            continue
        raw_s = np.asarray(ep.states, dtype=np.float64)
        raw_a = np.asarray(ep.actions, dtype=np.float64)
        # Evaluate non-overlapping windows from each held-out test episode
        for start in range(0, ep.length - horizon + 1, horizon):
            s_true = raw_s[start : start + horizon + 1]
            a_seq = raw_a[start : start + horizon]
            s_pred = model.predict_raw_rollout(s_true[0], a_seq)

            dq = _angle_diff(s_pred[1:, :2], s_true[1:, :2])
            dv = s_pred[1:, 2:] - s_true[1:, 2:]
            err = np.concatenate([dq, dv], axis=-1)
            step_sq_errs += np.mean(err**2, axis=-1)

            for t in range(horizon):
                ee_p = oracle.end_effector_xy(s_pred[t + 1])
                ee_t = oracle.end_effector_xy(s_true[t + 1])
                ee_sq_errs[t] += float(np.sum((ee_p - ee_t) ** 2))
            count += 1

    per_step = np.sqrt(step_sq_errs / max(1, count))
    ee_per_step = np.sqrt(ee_sq_errs / max(1, count))
    return RolloutMetrics(
        model_name=model_name,
        horizon=horizon,
        one_step_rmse=float(per_step[0]),
        horizon_rmse=float(per_step[-1]),
        ee_horizon_rmse_m=float(ee_per_step[-1]),
        per_step_rmse=[round(float(x), 6) for x in per_step],
    )


def verify_energy_conservation(steps: int = 200) -> tuple[bool, float]:
    """Verify RK4 physics oracle conserves E = T + V when damping=0 and tau=0."""
    cfg = PlanarArmConfig(damping=0.0, dt=0.02, substeps=4)
    oracle = PlanarArmOracle(config=cfg, envelope=SafetyEnvelope(max_joint_vel_rad_s=1e6))
    s = np.array([0.8, -0.6, 0.4, -0.3], dtype=np.float64)
    e0 = oracle.mechanical_energy(s)
    max_drift = 0.0
    zero_u = np.zeros(2, dtype=np.float64)
    for _ in range(steps):
        s = oracle.step(s, zero_u)
        max_drift = max(max_drift, abs(oracle.mechanical_energy(s) - e0))
    return max_drift < 1e-4, float(max_drift)


def grade_world_model(
    task_id: str,
    rollout: RolloutMetrics,
    plans: list[PlanEpisodeResult],
    max_horizon_rmse: float = 0.65,
    max_ee_rmse_m: float = 0.15,
    min_success_rate: float = 0.75,
) -> WorldModelVerdict:
    """Produce a machine-checkable LISA verdict from rollout + planning evidence."""
    energy_ok, energy_drift = verify_energy_conservation()
    success_rate = sum(1 for p in plans if p.solved) / max(1, len(plans))
    total_collisions = sum(p.collision_count for p in plans)
    total_joint_viols = sum(p.joint_limit_violations for p in plans)
    mean_goal_err = float(np.mean([p.final_error_m for p in plans])) if plans else math.inf

    checks = [
        OracleCheck(
            check_id="oracle_energy_conservation",
            severity=CheckSeverity.PASS if energy_ok else CheckSeverity.FAIL,
            measured={"max_energy_drift_J": round(energy_drift, 8)},
            expected="max_energy_drift_J < 1e-4 (conservative RK4 self-check)",
            diagnosis="RK4 physics oracle conserves energy within tolerance" if energy_ok else "integrator drift exceeded bound",
        ),
        OracleCheck(
            check_id="open_loop_rollout_rmse",
            severity=CheckSeverity.PASS if rollout.horizon_rmse <= max_horizon_rmse else CheckSeverity.FAIL,
            measured={
                "one_step_rmse": round(rollout.one_step_rmse, 5),
                "horizon_rmse": round(rollout.horizon_rmse, 5),
                "ee_horizon_rmse_m": round(rollout.ee_horizon_rmse_m, 5),
            },
            expected=f"horizon_rmse <= {max_horizon_rmse} and ee_horizon_rmse_m <= {max_ee_rmse_m}",
            diagnosis=(
                f"{rollout.horizon}-step rollout RMSE={rollout.horizon_rmse:.4f}, EE error={rollout.ee_horizon_rmse_m:.4f}m"
            ),
        ),
        OracleCheck(
            check_id="closed_loop_safety",
            severity=CheckSeverity.PASS if (total_collisions == 0 and total_joint_viols == 0) else CheckSeverity.FAIL,
            measured={
                "total_collisions": float(total_collisions),
                "total_joint_violations": float(total_joint_viols),
            },
            expected="0 obstacle collisions and 0 joint-limit violations",
            diagnosis="all executed trajectories stayed inside safety envelope"
            if (total_collisions == 0 and total_joint_viols == 0)
            else f"SAFETY VIOLATION: collisions={total_collisions}, joint_viols={total_joint_viols}",
        ),
        OracleCheck(
            check_id="closed_loop_planning_success",
            severity=CheckSeverity.PASS if success_rate >= min_success_rate else CheckSeverity.FAIL,
            measured={
                "success_rate": round(success_rate, 4),
                "mean_final_error_m": round(mean_goal_err, 5),
            },
            expected=f"success_rate >= {min_success_rate:.2f}",
            diagnosis=f"MPC solved {sum(p.solved for p in plans)}/{len(plans)} tasks (mean error {mean_goal_err:.4f}m)",
        ),
    ]

    passed = sum(1 for c in checks if c.passed)
    solved = (passed == len(checks)) and (rollout.ee_horizon_rmse_m <= max_ee_rmse_m)
    return WorldModelVerdict(
        task_id=task_id,
        model_name=rollout.model_name,
        solved=solved,
        score=round(passed / len(checks), 4),
        checks=checks,
        metrics={
            "one_step_rmse": round(rollout.one_step_rmse, 5),
            "horizon_rmse": round(rollout.horizon_rmse, 5),
            "ee_horizon_rmse_m": round(rollout.ee_horizon_rmse_m, 5),
            "planning_success_rate": round(success_rate, 4),
            "mean_final_error_m": round(mean_goal_err, 5),
            "total_collisions": float(total_collisions),
        },
    )


def render_benchmark_svg(
    out_svg: Path,
    rollouts: list[RolloutMetrics],
    plan_groups: dict[str, list[PlanEpisodeResult]],
    oracle: PlanarArmOracle,
) -> None:
    """Render a 3-panel publication-grade SVG comparing models & trajectories."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.2), dpi=140)
    fig.patch.set_facecolor("#ffffff")
    colors = {
        "wm-1step": "#d97706",
        "wm-multistep": "#1d4ed8",
        "oracle-cem": "#059669",
        "random": "#94a3b8",
    }

    # Panel 1: Open-loop rollout drift over horizon
    ax = axes[0]
    for rm in rollouts:
        xs = np.arange(1, len(rm.per_step_rmse) + 1)
        ax.plot(
            xs,
            rm.per_step_rmse,
            marker="o",
            markersize=3.2,
            linewidth=2.0,
            label=f"{rm.model_name} (H={rm.horizon}: {rm.horizon_rmse:.3f})",
            color=colors.get(rm.model_name, "#334155"),
        )
    ax.set_title("1. Open-Loop Rollout Drift (Held-Out Test)", fontsize=10, fontweight="bold")
    ax.set_xlabel("Prediction Horizon (steps @ 25 Hz)", fontsize=9)
    ax.set_ylabel("State RMSE (rad / rad·s⁻¹)", fontsize=9)
    ax.grid(True, alpha=0.25)
    ax.legend(fontsize=8, frameon=True)

    # Panel 2: Sample closed-loop EE workspace trajectory with obstacle
    ax = axes[1]
    theta = np.linspace(0, 2 * math.pi, 120)
    reach = oracle.cfg.l1 + oracle.cfg.l2
    ax.plot(reach * np.cos(theta), reach * np.sin(theta), "--", color="#cbd5e1", linewidth=1.0)
    for obs in oracle.obstacles:
        circ = plt.Circle((obs.x, obs.y), obs.radius, color="#ef4444", alpha=0.28, label="Obstacle")
        ax.add_patch(circ)
        ax.add_patch(plt.Circle((obs.x, obs.y), obs.radius, fill=False, edgecolor="#b91c1c", linewidth=1.2))
    for name in ("random", "wm-1step", "wm-multistep", "oracle-cem"):
        if name in plan_groups and plan_groups[name]:
            p = plan_groups[name][0]
            traj = np.asarray(p.ee_trajectory)
            ax.plot(
                traj[:, 0],
                traj[:, 1],
                linewidth=2.0 if name != "random" else 1.1,
                alpha=0.95 if name != "random" else 0.55,
                color=colors.get(name, "#334155"),
                label=f"{name} ({p.final_error_m*100:.1f} cm)",
            )
            ax.scatter([p.target_xy[0]], [p.target_xy[1]], marker="*", s=110, color="#0f172a", zorder=6)
    ax.set_aspect("equal")
    ax.set_xlim(-1.08, 1.08)
    ax.set_ylim(-1.08, 1.08)
    ax.set_title("2. Closed-Loop MPC Trajectory (Task #1)", fontsize=10, fontweight="bold")
    ax.set_xlabel("Workspace X (m)", fontsize=9)
    ax.set_ylabel("Workspace Y (m)", fontsize=9)
    ax.grid(True, alpha=0.25)
    ax.legend(fontsize=7.5, loc="lower left")

    # Panel 3: Mean final goal error & success rate across benchmark tasks
    ax = axes[2]
    names = [n for n in ("random", "wm-1step", "wm-multistep", "oracle-cem") if n in plan_groups]
    errs = [float(np.mean([p.final_error_m for p in plan_groups[n]])) * 100.0 for n in names]
    succ = [100.0 * sum(p.solved for p in plan_groups[n]) / len(plan_groups[n]) for n in names]
    bars = ax.bar(names, errs, color=[colors.get(n, "#334155") for n in names], width=0.55)
    for bar, sr in zip(bars, succ):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height() + 1.5,
            f"SR {sr:.0f}%",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
        )
    ax.set_title("3. MPC Goal Error & Success Rate", fontsize=10, fontweight="bold")
    ax.set_ylabel("Mean Final EE Error (cm, lower is better)", fontsize=9)
    ax.set_ylim(0, max(errs) * 1.28 + 5.0)
    ax.grid(True, axis="y", alpha=0.25)

    plt.tight_layout()
    out_svg.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_svg, format="svg")
    plt.close(fig)


def run_benchmark(
    out_dir: Path,
    n_episodes: int = 160,
    epochs: int = 60,
    eval_horizon: int = 20,
    seed: int = 42,
    svg_path: Path | None = None,
) -> dict[str, object]:
    """Run the full reproducible World Model + Physics Oracle benchmark end to end."""
    obstacles = (Obstacle(x=0.32, y=0.38, radius=0.11),)
    oracle = PlanarArmOracle(
        config=PlanarArmConfig(),
        envelope=SafetyEnvelope(),
        obstacles=obstacles,
    )
    episodes = collect_episodes(oracle, n_episodes=n_episodes, episode_length=50, seed=seed)
    split = split_episodes(episodes, seed=seed, action_scale=oracle.envelope.max_torque)

    # Train 1-step teacher-forcing vs K=8 multi-step latent consistency world models
    wm_1, _ = train_world_model(
        split,
        TrainConfig(rollout_horizon=1, epochs=epochs, seed=seed),
        model_name="wm-1step",
    )
    wm_multi, _ = train_world_model(
        split,
        TrainConfig(rollout_horizon=8, epochs=epochs, seed=seed),
        model_name="wm-multistep",
    )

    rm_1 = evaluate_rollout(wm_1, oracle, split, horizon=eval_horizon, model_name="wm-1step")
    rm_multi = evaluate_rollout(wm_multi, oracle, split, horizon=eval_horizon, model_name="wm-multistep")

    # 4 deterministic obstacle-aware reach tasks
    tasks = [
        (np.array([-1.2, 0.4, 0.0, 0.0]), (0.68, 0.25)),
        (np.array([-0.5, -0.8, 0.0, 0.0]), (0.15, 0.82)),
        (np.array([1.8, -0.7, 0.0, 0.0]), (-0.65, 0.35)),
        (np.array([-2.1, 0.5, 0.0, 0.0]), (0.55, -0.55)),
    ]
    cem_cfg = CEMConfig()

    plan_groups: dict[str, list[PlanEpisodeResult]] = {
        "random": [],
        "wm-1step": [],
        "wm-multistep": [],
        "oracle-cem": [],
    }
    oracle_adapter = OracleBatchAdapter(oracle)

    for i, (s0, target) in enumerate(tasks):
        plan_groups["random"].append(run_closed_loop_plan(oracle, s0, target, None, "random", cem_cfg=cem_cfg, seed=100 + i))
        plan_groups["wm-1step"].append(run_closed_loop_plan(oracle, s0, target, wm_1, "wm-1step", cem_cfg=cem_cfg, seed=100 + i))
        plan_groups["wm-multistep"].append(
            run_closed_loop_plan(oracle, s0, target, wm_multi, "wm-multistep", cem_cfg=cem_cfg, seed=100 + i)
        )
        plan_groups["oracle-cem"].append(
            run_closed_loop_plan(oracle, s0, target, oracle_adapter, "oracle-cem", cem_cfg=cem_cfg, seed=100 + i)
        )

    verdict_1 = grade_world_model("planar-arm-2dof-wm", rm_1, plan_groups["wm-1step"])
    verdict_multi = grade_world_model("planar-arm-2dof-wm", rm_multi, plan_groups["wm-multistep"])

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "verdict_wm_1step.json").write_text(verdict_1.to_json(), encoding="utf-8")
    (out_dir / "verdict_wm_multistep.json").write_text(verdict_multi.to_json(), encoding="utf-8")

    summary = {
        "dataset": {
            "total_episodes": len(episodes),
            "train_episodes": len(split.train),
            "val_episodes": len(split.val),
            "test_episodes": len(split.test),
            "group_split": "episode_id (zero leakage)",
        },
        "rollouts": {
            "wm-1step": {
                "one_step_rmse": round(rm_1.one_step_rmse, 5),
                "horizon_rmse": round(rm_1.horizon_rmse, 5),
                "ee_horizon_rmse_m": round(rm_1.ee_horizon_rmse_m, 5),
            },
            "wm-multistep": {
                "one_step_rmse": round(rm_multi.one_step_rmse, 5),
                "horizon_rmse": round(rm_multi.horizon_rmse, 5),
                "ee_horizon_rmse_m": round(rm_multi.ee_horizon_rmse_m, 5),
            },
        },
        "planning": {
            name: {
                "success_rate": round(sum(p.solved for p in plist) / len(plist), 4),
                "mean_final_error_m": round(float(np.mean([p.final_error_m for p in plist])), 5),
                "total_collisions": sum(p.collision_count for p in plist),
            }
            for name, plist in plan_groups.items()
        },
        "verdicts": {
            "wm-1step": {"solved": verdict_1.solved, "score": verdict_1.score},
            "wm-multistep": {"solved": verdict_multi.solved, "score": verdict_multi.score},
        },
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    target_svg = svg_path or (out_dir / "world-model-benchmark.svg")
    render_benchmark_svg(target_svg, [rm_1, rm_multi], plan_groups, oracle)
    return summary


if __name__ == "__main__":
    result = run_benchmark(
        out_dir=Path(".lisa/world-model-bench"),
        svg_path=Path("docs/media/world-model-benchmark.svg"),
    )
    print(json.dumps(result, indent=2))
