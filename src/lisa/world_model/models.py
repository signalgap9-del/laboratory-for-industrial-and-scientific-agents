"""Latent Dynamics World Model in PyTorch (JEPA / TD-MPC2 style).

Architecture:
    - Encoder h_theta: smooth normalized state x_t -> latent z_t (LayerNorm + SiLU)
    - Residual latent dynamics d_theta: (z_t, a_t) -> z_{t+1} = LayerNorm(z_t + f(z_t, a_t))
    - State readout g_theta: z_t -> reconstructed normalized state x_hat_t

Training objective compares two concrete recipes on identical data:
    - ``rollout_horizon = 1``: 1-step teacher forcing only (prone to compounding drift)
    - ``rollout_horizon = K`` (e.g., K=8): multi-step open-loop latent consistency
      against stop-gradient target embeddings + multi-step state reconstruction loss.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from .dataset import DatasetSplit, build_sequence_windows, decode_state, encode_state


@dataclass(frozen=True)
class TrainConfig:
    """Hyperparameters for latent world-model training."""

    latent_dim: int = 64
    hidden_dim: int = 128
    rollout_horizon: int = 8
    epochs: int = 60
    batch_size: int = 128
    lr: float = 2e-3
    weight_decay: float = 1e-4
    latent_loss_weight: float = 0.5
    state_noise_std: float = 0.01
    seed: int = 42


@dataclass
class TrainHistory:
    model_name: str
    train_losses: list[float]
    val_losses: list[float]


class LatentWorldModel(nn.Module):
    """Residual latent-space dynamics world model with state readout."""

    def __init__(
        self,
        state_dim: int = 6,
        action_dim: int = 2,
        latent_dim: int = 64,
        hidden_dim: int = 128,
        state_mean: np.ndarray | None = None,
        state_std: np.ndarray | None = None,
        action_scale: float = 6.0,
    ) -> None:
        super().__init__()
        self.state_dim = state_dim
        self.action_dim = action_dim
        self.latent_dim = latent_dim

        self.encoder = nn.Sequential(
            nn.Linear(state_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.SiLU(),
            nn.Linear(hidden_dim, latent_dim),
            nn.LayerNorm(latent_dim),
        )
        self.dynamics = nn.Sequential(
            nn.Linear(latent_dim + action_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.SiLU(),
            nn.Linear(hidden_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.SiLU(),
            nn.Linear(hidden_dim, latent_dim),
        )
        self.post_norm = nn.LayerNorm(latent_dim)
        self.decoder = nn.Sequential(
            nn.Linear(latent_dim, hidden_dim),
            nn.SiLU(),
            nn.Linear(hidden_dim, state_dim),
        )

        mean = np.zeros(state_dim, dtype=np.float32) if state_mean is None else state_mean
        std = np.ones(state_dim, dtype=np.float32) if state_std is None else state_std
        self.register_buffer("state_mean", torch.as_tensor(mean, dtype=torch.float32))
        self.register_buffer("state_std", torch.as_tensor(std, dtype=torch.float32))
        self.register_buffer("action_scale", torch.tensor(float(action_scale), dtype=torch.float32))

    def encode(self, x_norm: torch.Tensor) -> torch.Tensor:
        return self.encoder(x_norm)

    def step_latent(self, z: torch.Tensor, a_norm: torch.Tensor) -> torch.Tensor:
        delta = self.dynamics(torch.cat([z, a_norm], dim=-1))
        return self.post_norm(z + delta)

    def decode(self, z: torch.Tensor) -> torch.Tensor:
        return self.decoder(z)

    def rollout_normalized(self, x0_norm: torch.Tensor, a_norm_seq: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        """Autoregressively predict [B, H, latent_dim] and [B, H, state_dim]."""
        z = self.encode(x0_norm)
        zs: list[torch.Tensor] = []
        xs: list[torch.Tensor] = []
        for t in range(a_norm_seq.shape[1]):
            z = self.step_latent(z, a_norm_seq[:, t, :])
            zs.append(z)
            xs.append(self.decode(z))
        return torch.stack(zs, dim=1), torch.stack(xs, dim=1)

    @torch.no_grad()
    def predict_raw_rollout(self, raw_state: np.ndarray, raw_actions: np.ndarray) -> np.ndarray:
        """Predict raw states [H+1, 4] from initial raw state [4] and actions [H, 2]."""
        self.eval()
        enc0 = encode_state(raw_state)
        x0 = (torch.as_tensor(enc0, dtype=torch.float32, device=self.state_mean.device) - self.state_mean) / self.state_std
        a_norm = torch.as_tensor(raw_actions, dtype=torch.float32, device=self.state_mean.device) / self.action_scale
        _, x_pred = self.rollout_normalized(x0.unsqueeze(0), a_norm.unsqueeze(0))
        x_unnorm = (x_pred[0] * self.state_std + self.state_mean).cpu().numpy()
        raw_pred = decode_state(x_unnorm)
        out = np.zeros((len(raw_actions) + 1, 4), dtype=np.float64)
        out[0] = np.asarray(raw_state, dtype=np.float64)
        out[1:] = raw_pred
        return out

    @torch.no_grad()
    def predict_batch_raw_rollout(self, raw_state: np.ndarray, action_seqs: np.ndarray) -> np.ndarray:
        """Vectorized rollout for MPC planning: action_seqs [N, H, 2] -> raw states [N, H, 4]."""
        self.eval()
        n = action_seqs.shape[0]
        enc0 = encode_state(raw_state)
        x0 = (torch.as_tensor(enc0, dtype=torch.float32, device=self.state_mean.device) - self.state_mean) / self.state_std
        x0_batch = x0.unsqueeze(0).expand(n, -1)
        a_norm = torch.as_tensor(action_seqs, dtype=torch.float32, device=self.state_mean.device) / self.action_scale
        _, x_pred = self.rollout_normalized(x0_batch, a_norm)
        x_unnorm = (x_pred * self.state_std + self.state_mean).cpu().numpy()
        q1 = np.arctan2(x_unnorm[:, :, 0], x_unnorm[:, :, 1])
        q2 = np.arctan2(x_unnorm[:, :, 2], x_unnorm[:, :, 3])
        return np.stack([q1, q2, x_unnorm[:, :, 4], x_unnorm[:, :, 5]], axis=-1).astype(np.float64)


def train_world_model(
    split: DatasetSplit,
    cfg: TrainConfig,
    model_name: str = "latent-wm",
    device: str = "cpu",
) -> tuple[LatentWorldModel, TrainHistory]:
    """Train a LatentWorldModel with configurable multi-step rollout consistency."""
    torch.manual_seed(cfg.seed)
    np.random.seed(cfg.seed)

    s_tr, a_tr = build_sequence_windows(
        split.train, cfg.rollout_horizon, split.state_mean, split.state_std, split.action_scale
    )
    s_va, a_va = build_sequence_windows(
        split.val, cfg.rollout_horizon, split.state_mean, split.state_std, split.action_scale
    )

    dev = torch.device(device)
    s_tr_t = torch.as_tensor(s_tr, dtype=torch.float32, device=dev)
    a_tr_t = torch.as_tensor(a_tr, dtype=torch.float32, device=dev)
    s_va_t = torch.as_tensor(s_va, dtype=torch.float32, device=dev)
    a_va_t = torch.as_tensor(a_va, dtype=torch.float32, device=dev)

    model = LatentWorldModel(
        state_dim=6,
        action_dim=2,
        latent_dim=cfg.latent_dim,
        hidden_dim=cfg.hidden_dim,
        state_mean=split.state_mean,
        state_std=split.state_std,
        action_scale=split.action_scale,
    ).to(dev)

    opt = torch.optim.AdamW(model.parameters(), lr=cfg.lr, weight_decay=cfg.weight_decay)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=cfg.epochs)

    train_losses: list[float] = []
    val_losses: list[float] = []
    n_samples = s_tr_t.shape[0]

    def _loss(s_batch: torch.Tensor, a_batch: torch.Tensor, noisy: bool) -> torch.Tensor:
        x0 = s_batch[:, 0, :]
        if noisy and cfg.state_noise_std > 0.0:
            x0 = x0 + torch.randn_like(x0) * cfg.state_noise_std
        z_pred, x_pred = model.rollout_normalized(x0, a_batch)
        x_true = s_batch[:, 1:, :]
        # Stop-gradient target latents (JEPA / TD-MPC2 consistency term)
        with torch.no_grad():
            z_true = model.encode(x_true.reshape(-1, 6)).reshape_as(z_pred)
        recon_loss = F.smooth_l1_loss(x_pred, x_true)
        latent_loss = F.mse_loss(z_pred, z_true)
        # Anchor encoder/decoder reconstruction at t=0
        z0 = model.encode(s_batch[:, 0, :])
        id_loss = F.smooth_l1_loss(model.decode(z0), s_batch[:, 0, :])
        return recon_loss + cfg.latent_loss_weight * latent_loss + 0.25 * id_loss

    for _ in range(cfg.epochs):
        model.train()
        perm = torch.randperm(n_samples, device=dev)
        epoch_loss = 0.0
        batches = 0
        for start in range(0, n_samples, cfg.batch_size):
            idx = perm[start : start + cfg.batch_size]
            opt.zero_grad(set_to_none=True)
            loss = _loss(s_tr_t[idx], a_tr_t[idx], noisy=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
            opt.step()
            epoch_loss += float(loss.item())
            batches += 1
        sched.step()
        train_losses.append(epoch_loss / max(1, batches))

        model.eval()
        with torch.no_grad():
            val_losses.append(float(_loss(s_va_t, a_va_t, noisy=False).item()))

    return model, TrainHistory(model_name=model_name, train_losses=train_losses, val_losses=val_losses)
