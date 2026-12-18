"""Deterministic dataset collection with strict episode-level group splitting.

Anti-leakage invariant: frames from the same episode NEVER cross the train /
validation / test boundary. State representations use sin/cos angle encoding
``[sin(q1), cos(q1), sin(q2), cos(q2), dq1, dq2]`` so wrap-around at +/-pi
never creates artificial discontinuities for neural world models.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .physics import PlanarArmOracle
from .types import Episode


def encode_state(state: np.ndarray) -> np.ndarray:
    """Convert raw [q1, q2, dq1, dq2] -> smooth 6D [sin q1, cos q1, sin q2, cos q2, dq1, dq2]."""
    s = np.asarray(state, dtype=np.float32)
    single = s.ndim == 1
    if single:
        s = s[None, :]
    q1, q2, dq1, dq2 = s[:, 0], s[:, 1], s[:, 2], s[:, 3]
    out = np.stack([np.sin(q1), np.cos(q1), np.sin(q2), np.cos(q2), dq1, dq2], axis=-1)
    return out[0] if single else out


def decode_state(encoded: np.ndarray) -> np.ndarray:
    """Convert smooth 6D encoding back to raw [q1, q2, dq1, dq2]."""
    e = np.asarray(encoded, dtype=np.float64)
    single = e.ndim == 1
    if single:
        e = e[None, :]
    q1 = np.arctan2(e[:, 0], e[:, 1])
    q2 = np.arctan2(e[:, 2], e[:, 3])
    out = np.stack([q1, q2, e[:, 4], e[:, 5]], axis=-1)
    return out[0] if single else out


@dataclass(frozen=True)
class DatasetSplit:
    """Episode-grouped train / val / test partitions with normalization stats."""

    train: list[Episode]
    val: list[Episode]
    test: list[Episode]
    state_mean: np.ndarray   # shape [6]
    state_std: np.ndarray    # shape [6]
    action_scale: float

    def assert_no_episode_leakage(self) -> None:
        tr = {e.episode_id for e in self.train}
        va = {e.episode_id for e in self.val}
        te = {e.episode_id for e in self.test}
        if (tr & va) or (tr & te) or (va & te):
            raise AssertionError("Episode leakage detected across dataset splits")


def collect_episodes(
    oracle: PlanarArmOracle,
    n_episodes: int = 160,
    episode_length: int = 50,
    seed: int = 42,
) -> list[Episode]:
    """Collect diverse excitation trajectories (smooth + step + PD-guided).

    Mixing correlated smooth torques, random pulses, and random PD targets
    covers both free-swing dynamics and active braking/positioning regimes.
    """
    rng = np.random.default_rng(seed)
    max_tau = oracle.envelope.max_torque
    episodes: list[Episode] = []

    for ep_id in range(n_episodes):
        q0 = rng.uniform(-2.6, 2.6, size=2)
        dq0 = rng.uniform(-2.0, 2.0, size=2)
        s = np.concatenate([q0, dq0]).astype(np.float64)
        states = [s.tolist()]
        actions: list[list[float]] = []

        mode = ep_id % 3
        prev_u = np.zeros(2, dtype=np.float64)
        q_target = rng.uniform(-2.2, 2.2, size=2)

        for t in range(episode_length):
            if mode == 0:
                # Correlated smooth random excitation (AR(1))
                u = 0.78 * prev_u + rng.normal(0.0, 0.42 * max_tau, size=2)
            elif mode == 1:
                # Multi-frequency sinusoidal + impulse exploration
                u = rng.uniform(-max_tau, max_tau, size=2) if (t % 6 == 0) else prev_u * 0.92
            else:
                # Noisy PD controller toward changing joint targets (rich braking data)
                if t % 20 == 0:
                    q_target = rng.uniform(-2.2, 2.2, size=2)
                err = np.arctan2(np.sin(q_target - s[:2]), np.cos(q_target - s[:2]))
                u = 4.5 * err - 1.2 * s[2:] + rng.normal(0.0, 0.8, size=2)

            u = np.clip(u, -max_tau, max_tau)
            s = oracle.step(s, u)
            actions.append(u.tolist())
            states.append(s.tolist())
            prev_u = u

        episodes.append(Episode(episode_id=ep_id, states=states, actions=actions, dt=oracle.cfg.dt))

    return episodes


def split_episodes(
    episodes: list[Episode],
    train_frac: float = 0.75,
    val_frac: float = 0.125,
    seed: int = 42,
    action_scale: float = 6.0,
) -> DatasetSplit:
    """Group-split by whole episode_id and compute stats on train split ONLY."""
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(episodes))
    n_train = max(1, int(len(episodes) * train_frac))
    n_val = max(1, int(len(episodes) * val_frac))

    train = [episodes[i] for i in idx[:n_train]]
    val = [episodes[i] for i in idx[n_train : n_train + n_val]]
    test = [episodes[i] for i in idx[n_train + n_val :]]
    if not test:
        test = [val[-1]]
        val = val[:-1] or train[-1:]

    enc_train = np.concatenate([encode_state(np.asarray(ep.states)) for ep in train], axis=0)
    mean = enc_train.mean(axis=0).astype(np.float32)
    std = np.maximum(enc_train.std(axis=0), 1e-3).astype(np.float32)

    split = DatasetSplit(
        train=train,
        val=val,
        test=test,
        state_mean=mean,
        state_std=std,
        action_scale=action_scale,
    )
    split.assert_no_episode_leakage()
    return split


def build_sequence_windows(
    episodes: list[Episode],
    horizon: int,
    state_mean: np.ndarray,
    state_std: np.ndarray,
    action_scale: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Extract normalized sliding windows: states [N, H+1, 6], actions [N, H, 2]."""
    s_windows: list[np.ndarray] = []
    a_windows: list[np.ndarray] = []
    for ep in episodes:
        if ep.length < horizon:
            continue
        enc = (encode_state(np.asarray(ep.states, dtype=np.float32)) - state_mean) / state_std
        act = np.asarray(ep.actions, dtype=np.float32) / action_scale
        for start in range(0, ep.length - horizon + 1):
            s_windows.append(enc[start : start + horizon + 1])
            a_windows.append(act[start : start + horizon])
    return np.asarray(s_windows, dtype=np.float32), np.asarray(a_windows, dtype=np.float32)
