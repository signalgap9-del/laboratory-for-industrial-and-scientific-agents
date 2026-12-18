# World Models — Open-Source Stack, Simulators, and Training Methods

*Date-stamped: 2026-12-18. All repositories, licenses, benchmark figures, and VRAM requirements below were verified against primary sources (GitHub repositories, official documentation, and conference papers) in December 2026.*

---

## 1. Taxonomy: Four Distinct World-Model Families

"World model" in 2026 refers to four fundamentally different model families with different inputs, losses, latency budgets, and control roles. Picking the wrong family for a task is the most common failure mode.

| Family | What it predicts | Core training objective | Control / planning loop | Primary use case |
|---|---|---|---|---|
| **1. Latent Dynamics (JEPA / MBRL)** | Next latent embedding $z_{t+1} = f_\theta(z_t, a_t)$ (no pixel decoder) | Teacher-forcing + multi-step latent rollout ($\ell_1$/MSE + collapse prevention) or TD loss | Online planning (**CEM / MPPI**) or imagination-based actor-critic | Fast visual/state control, low VRAM, sample-efficient robot tasks |
| **2. Video Foundation World Models** | Future RGB frames + latent actions + expected cumulative value | Latent video diffusion / flow matching with **latent frame injection** | Direct action chunking or **Best-of-N** value-ranked rollout search | Generalist multi-view visual manipulation, sim/real teleop adaptation |
| **3. Continuum / Mesh Physics Surrogates** | Next 3D mesh/field state $u_{t+1}$ (stress, temperature, deformation, flow) | Supervised rollout loss on FEM/CFD trajectories + rollout noise (`pushforward`) | Surrogate inside RL / trajectory optimization (1,000× faster than FEM) | Thermal distortion, fluid/molten-pool dynamics, structural mechanics, molding |
| **4. Executable / Code World Models + GPU Simulators** | Explicit 3D physical scenes / equations executed by a deterministic engine | Program synthesis / Real2Sim system identification + prediction-vs-simulator verification | **Ground-truth physics oracle**, large-batch GPU RL, Sim2Real transfer | Collision/kinematic gating, contact-rich RL, verifiable physical benchmarks |

---

## 2. Verified Open-Source Repositories (December 2026)

### Family 1 — Latent Action-Conditioned World Models (Control & Planning)

| Repository | License | Hardware / VRAM | Key Mechanism & Notes |
|---|---|---|---|
| [`facebookresearch/vjepa2`](https://github.com/facebookresearch/vjepa2) (`V-JEPA 2` / `2.1` / `2-AC`) | MIT (utils Apache-2.0) | 1 GPU (ViT-B to ViT-g) | Self-supervised video encoder (`V-JEPA 2.1` released Mar 2026) + action-conditioned latent predictor (`V-JEPA 2-AC`) post-trained on small robot trajectory sets; plans via **CEM** from goal images. |
| [`nicklashansen/tdmpc2`](https://github.com/nicklashansen/tdmpc2) (`TD-MPC2`) | MIT | 8–24 GB VRAM (1M–317M params) | Decoder-free implicit latent world model + **MPPI** planner. Supports state or pixels, single-task online RL and multi-task offline RL. Ships **324 open checkpoints** and 545M/345M transition datasets (DMControl, Meta-World, ManiSkill2, MyoSuite). |
| [`latent-horizon/pytorch-world`](https://github.com/latent-horizon/pytorch-world) | Open source | 1 GPU | Unified PyTorch benchmark training and comparing **V-JEPA 2-AC, DINO-WM, TD-MPC2, LeWM, PLDM** on the exact same episodes and goal-reaching protocol. |
| [`Open-Superintelligence-Lab/latent-world-model-planning`](https://github.com/Open-Superintelligence-Lab/latent-world-model-planning) | Open source | Laptop / 1 GPU (<2 GB for small runs) | Reproducible baseline harness comparing **DINO-WM, DreamerV3, TD-MPC2, DIAMOND, V-JEPA 2-AC** with CEM planning on PointMaze, Wall, PushT. |

### Family 2 — Video Foundation World Models for Robot Control

| Repository | License | Hardware / VRAM | Key Mechanism & Notes |
|---|---|---|---|
| [`NVlabs/cosmos-policy`](https://github.com/nvlabs/cosmos-policy) (ICLR 2026, NVIDIA + Stanford) | Apache-2.0 | **6.0–8.9 GB VRAM** inference (1 GPU) | Single-stage post-training of `Cosmos-Predict2-2B` / `Cosmos-Predict2.5-2B-Video2World` with **latent frame injection** (no architecture changes): jointly generates action chunks, future camera/proprioceptive states, and cumulative reward values. Benchmarks: **98.5% LIBERO**, **67.1% RoboCasa**, **93.6% real-world ALOHA 2** bimanual manipulation. Supports direct policy mode and Best-of-N model-based planning. |

### Family 3 — Continuum Physics / Mesh & Operator World Models

| Repository | License | Hardware / VRAM | Key Mechanism & Notes |
|---|---|---|---|
| [`NVIDIA/physicsnemo`](https://github.com/NVIDIA/physicsnemo) (`pip install "nvidia-physicsnemo[cu13]"`) | Apache-2.0 | 1 GPU → multi-GPU (`DDP` / `FSDP2` / `ShardTensor`) | PyTorch-native framework for **MeshGraphNet / HybridMeshGraphNet** (unstructured 3D mesh GNNs for transient large deformation & fluid/thermal dynamics), **Transolver / GeoTransolver**, **FNO / DPOT** (neural PDE operators), and **DoMINO**. Includes Zarr/VTP FEM preprocessing (`PhysicsNeMo-Curator`) and multi-step rollout recipes. |

### Family 4 — GPU-Accelerated Simulators (Physics Oracles & RL Training Environments)

| Repository | License | Backend | Key Mechanism & Notes |
|---|---|---|---|
| [`google-deepmind/mujoco_playground`](https://github.com/google-deepmind/mujoco_playground) (v1.0, 2026) | Apache-2.0 | **PyTorch** + MuJoCo / MuJoCo Warp | Upgraded in 2026 from JAX preview to PyTorch sim-to-real toolchain: large-batch GPU RL (`RSL-RL`), **`mujoco.sysid` system identification** (fits sim dynamics to logged real hardware trajectories), leader-follower teleop with MCAP logging, zero-shot `--mode=sim` ↔ `--mode=real`, and agentic VLM manipulation (`SO-101`, `i2rt YAM`). |
| [`newton-physics/newton`](https://github.com/newton-physics/newton) (Linux Foundation: NVIDIA + DeepMind + Disney) | Apache-2.0 | **NVIDIA Warp** (GPU, differentiable) | Unified multi-solver GPU physics engine coupling **MuJoCo Warp, Kamino, Skild Steel, VBD, implicit MPM, XPBD, Featherstone** on a shared `Model`/`State` over OpenUSD, MJCF, and URDF. |
| [`Genesis-Embodied-AI/genesis-world`](https://github.com/Genesis-Embodied-AI/genesis-world) | Apache-2.0 | **Quadrants** autodiff compiler (CUDA/ROCm/Metal/Vulkan) | Unified multi-physics engine (**Rigid + FEM + MPM + SPH/PBD** coupled in one scene), photorealistic Nyx renderer, and built-in autodiff for differentiable physics and parallel RL. |
| [`jsw7460/SimForge`](https://github.com/jsw7460/SimForge) | Open source | Cross-sim wrapper | Reference pattern for **training and evaluating one policy across three independent simulators** (Genesis, Newton, MuJoCo) — cross-sim differential validation before hardware. |

---

## 3. Concrete Training Recipes (How Each Family Is Actually Trained)

### Recipe A — Latent Action-Conditioned World Model (`V-JEPA 2-AC` / `DINO-WM`)
1. **Data**: Unlabeled or teleoperated episodes `[(o_0, a_0), (o_1, a_1), ..., (o_T)]` — **no reward labels required** to train the dynamics model.
2. **Frozen Encoder**: Encode RGB observations $o_t \to z_t = E_{\text{frozen}}(o_t)$ using pretrained `V-JEPA 2.1` or `DINOv2` patch embeddings.
3. **Action-Conditioned Predictor $P_\theta$**: Causal Transformer over $(z_{t-H:t}, a_{t-H:t})$ predicting $\hat{z}_{t+1}$.
4. **Loss**: Combine 1-step teacher-forcing loss and **2-to-$k$-step autoregressive rollout $\ell_1$/MSE loss** (crucial — 1-step loss alone drifts catastrophically at planning time):
   $$\mathcal{L} = \sum_{\tau=1}^{K} \left\| \hat{z}_{t+\tau} - \text{sg}(z_{t+\tau}) \right\|_1$$
5. **Planning at Test Time (MPC via CEM)**: Given current latent $z_t$ and goal latent $z_g$, sample $N$ action sequences ($N \approx 100\text{–}400$, horizon $H \approx 5\text{–}15$), roll out inside $P_\theta$, keep top-$k$ lowest distance $\|\hat{z}_{t+H} - z_g\|$, refit Gaussian over 3–5 iterations, execute first action, repeat.

### Recipe B — Implicit Model-Based RL (`TD-MPC2`)
1. **Data**: Replay buffer of transitions `(o_t, a_t, r_t, o_{t+1}, done)` — works both **online** (in MuJoCo Playground / Newton / Genesis) and **offline** (from logged datasets).
2. **Five Jointly Learned Components** (all in compact latent space $z_t = h_\theta(o_t)$):
   - Encoder $h_\theta$, Latent dynamics $d_\theta(z_t, a_t)$, Reward predictor $R_\theta(z_t, a_t)$, Value/Q-function $Q_\theta(z_t, a_t)$, Policy prior $\pi_\theta(z_t)$.
3. **Loss**: Joint multi-step latent consistency (SimNorm-normalized embeddings) + reward prediction + TD target loss over horizon $H=3\text{–}5$.
4. **Execution**: **MPPI (Model Predictive Path Integral)** sampling seeded by $\pi_\theta$, evaluating trajectories with $R_\theta + \gamma^H Q_\theta$ inside the learned latent dynamics.

### Recipe C — Video Foundation Policy & World Model (`Cosmos-Policy`)
1. **Base Checkpoint**: Start from `Cosmos-Predict2-2B-Video2World` (or `2.5-2B`).
2. **Latent Frame Injection**: Pack robot proprioception, action chunks, and scalar value estimates into the same latent tensor layout as video frames — **zero architectural changes** to the DiT video backbone.
3. **Stage 1 (Imitation + World Modeling)**: Fine-tune via standard diffusion/flow-matching denoising loss on demonstration episodes so a single forward pass predicts `(action_chunk, future_frames, future_value)`.
4. **Stage 2 (Experience Refinement)**: Collect real/sim rollout outcomes (success/failure), fine-tune the world-model and value heads on rollouts, and switch test-time inference to **Best-of-N planning** (sample $N$ candidate action chunks, simulate future frames + values, execute highest-value chunk).

### Recipe D — Continuum Physics Surrogate (`PhysicsNeMo` MeshGraphNet / Transolver)
1. **Offline Data Generation**: Run deterministic FEM/CFD solver (e.g., CalculiX, OpenFOAM, Genesis FEM/MPM) across a Latin Hypercube / DOE grid of 200–1,000 parameter and geometry trajectories; export meshes/fields to **Zarr / VTP**.
2. **Graph Construction**: Build mesh edges (topological connectivity) + world edges (proximity/contact radius) with relative coordinate features $(\Delta x, \|\Delta x\|)$ for translation equivariance.
3. **Rollout-Stable Training**: Inject calibrated Gaussian noise into input state $u_t + \epsilon$ during training (and optionally 2–4 step unrolled pushforward loss) so the GNN learns to recover from its own autoregressive error.
4. **Verification Gate**: Hold out unseen geometries/boundary conditions (strict **geometry/lot group split**, never random timestep split) and verify max nodal error against independent FEM replay before promoting the surrogate into an RL environment.

---

## 4. Recommended Hands-On Sequence (1–6× RTX PRO 5000 Blackwell)

1. **Step 1 — Latent World Model Baseline (1–2 days, 1 GPU)**: Clone `latent-horizon/pytorch-world` or `nicklashansen/tdmpc2`; run `V-JEPA 2-AC` vs `DINO-WM` vs `TD-MPC2` on a shared control benchmark to internalize latent rollout drift, CEM/MPPI planning, and sample efficiency.
2. **Step 2 — GPU Physics Oracle & System ID (1 week, 1 GPU)**: Run `google-deepmind/mujoco_playground` (PyTorch + MuJoCo Warp) or `newton-physics/newton`; train an RL policy, run cross-simulator validation (like `SimForge` across MuJoCo/Genesis/Newton), and verify `mujoco.sysid` parameter fitting against logged trajectories.
3. **Step 3 — Video World Model Policy (1 week, 1–2 GPUs)**: Fine-tune `NVlabs/cosmos-policy` (`Cosmos-Predict2-2B`, 6–9 GB inference VRAM) on LIBERO or RoboCasa, comparing direct action-chunk execution vs Best-of-N world-model planning.
4. **Step 4 — Continuum Physics Surrogate (1–2 weeks, 1–2 GPUs)**: Train a `NVIDIA/physicsnemo` `MeshGraphNet` / `Transolver` rollout model on Zarr FEM trajectories and verify error bounds against the ground-truth solver.
5. **Step 5 — LISA Integration**: Wrap the deterministic simulator (MuJoCo / Newton / Genesis / FEM) as an **independent LISA verifier oracle** that grades any proposed scene program, world-model rollout, or policy trajectory and emits replayable `evidence.json` bundles for post-training and `pass^k` promotion gates.
