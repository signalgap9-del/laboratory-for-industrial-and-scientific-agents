"""Verification tests for ``lisa.world_model``."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

torch = pytest.importorskip("torch")

from lisa.world_model import (  # noqa: E402
    CEMConfig,
    Obstacle,
    OracleBatchAdapter,
    PlanarArmConfig,
    PlanarArmOracle,
    TrainConfig,
    collect_episodes,
    decode_state,
    encode_state,
    evaluate_rollout,
    grade_world_model,
    run_benchmark,
    run_closed_loop_plan,
    split_episodes,
    train_world_model,
    verify_energy_conservation,
)


def test_rk4_oracle_conserves_mechanical_energy() -> None:
    """Analytical invariant: zero damping + zero torque must conserve E = T + V."""
    ok, max_drift = verify_energy_conservation(steps=250)
    assert ok, f"RK4 energy drift too high: {max_drift}"
    assert max_drift < 1e-4


def test_forward_kinematics_known_poses() -> None:
    oracle = PlanarArmOracle(PlanarArmConfig(l1=0.6, l2=0.4))
    elbow, ee = oracle.forward_kinematics(np.array([0.0, 0.0]))
    assert np.allclose(elbow, [0.6, 0.0], atol=1e-9)
    assert np.allclose(ee, [1.0, 0.0], atol=1e-9)

    elbow2, ee2 = oracle.forward_kinematics(np.array([math.pi / 2, -math.pi / 2]))
    assert np.allclose(elbow2, [0.0, 0.6], atol=1e-9)
    assert np.allclose(ee2, [0.4, 0.6], atol=1e-9)


def test_state_encoding_round_trip() -> None:
    raw = np.array([[0.3, -2.5, 1.2, -3.4], [-3.0, 2.9, -0.5, 0.8]], dtype=np.float64)
    decoded = decode_state(encode_state(raw))
    assert np.allclose(decoded, raw, atol=1e-5)


def test_episode_group_split_has_zero_leakage() -> None:
    oracle = PlanarArmOracle()
    episodes = collect_episodes(oracle, n_episodes=24, episode_length=25, seed=7)
    split = split_episodes(episodes, seed=7)
    split.assert_no_episode_leakage()
    assert len(split.train) + len(split.val) + len(split.test) == 24


def test_obstacle_clearance_detection() -> None:
    oracle = PlanarArmOracle(
        PlanarArmConfig(l1=0.5, l2=0.5),
        obstacles=(Obstacle(x=0.75, y=0.0, radius=0.1),),
    )
    # Link 2 passes straight through (0.75, 0.0) when q = [0, 0]
    assert oracle.min_obstacle_clearance(np.array([0.0, 0.0, 0.0, 0.0])) < 0.0
    # Arm pointing straight up along +y clears the obstacle at x=0.75
    assert oracle.min_obstacle_clearance(np.array([math.pi / 2, 0.0, 0.0, 0.0])) > 0.5


def test_multistep_world_model_trains_and_beats_random_in_mpc() -> None:
    oracle = PlanarArmOracle()
    episodes = collect_episodes(oracle, n_episodes=40, episode_length=35, seed=11)
    split = split_episodes(episodes, seed=11, action_scale=oracle.envelope.max_torque)

    wm, hist = train_world_model(
        split,
        TrainConfig(rollout_horizon=6, epochs=20, batch_size=64, seed=11),
        model_name="wm-test",
    )
    assert hist.train_losses[-1] < hist.train_losses[0] * 0.25

    rm = evaluate_rollout(wm, oracle, split, horizon=10, model_name="wm-test")
    assert rm.one_step_rmse < 0.8
    assert rm.horizon_rmse < 2.0

    s0 = np.array([-1.0, 0.3, 0.0, 0.0])
    target = (0.65, 0.25)
    cem = CEMConfig(horizon=8, n_samples=24, n_elites=6, n_iters=2)

    rand_res = run_closed_loop_plan(oracle, s0, target, None, "random", steps=20, cem_cfg=cem, seed=3)
    wm_res = run_closed_loop_plan(oracle, s0, target, wm, "wm-test", steps=20, cem_cfg=cem, seed=3)
    oracle_res = run_closed_loop_plan(
        oracle, s0, target, OracleBatchAdapter(oracle), "oracle-cem", steps=20, cem_cfg=cem, seed=3
    )

    assert wm_res.final_error_m < rand_res.final_error_m
    assert oracle_res.final_error_m < rand_res.final_error_m

    verdict = grade_world_model("test-task", rm, [wm_res], max_horizon_rmse=2.0, max_ee_rmse_m=0.5, min_success_rate=0.0)
    parsed = json.loads(verdict.to_json())
    assert parsed["task_id"] == "test-task"
    assert len(parsed["checks"]) == 4


def test_end_to_end_benchmark_writes_verdicts_and_svg(tmp_path: Path) -> None:
    svg_out = tmp_path / "bench.svg"
    summary = run_benchmark(
        out_dir=tmp_path / "out",
        n_episodes=24,
        epochs=8,
        eval_horizon=8,
        seed=5,
        svg_path=svg_out,
    )
    assert (tmp_path / "out" / "summary.json").exists()
    assert (tmp_path / "out" / "verdict_wm_multistep.json").exists()
    assert svg_out.exists()
    assert "<svg" in svg_out.read_text(encoding="utf-8")
    assert "wm-multistep" in summary["rollouts"]
