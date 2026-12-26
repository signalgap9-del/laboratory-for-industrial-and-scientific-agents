# Vertical Integration Stack: UAM, PLC/CNC, Electroplating, EDIT, and Theta

**Date:** 2026-12-26
**Status:** Verified literature & architecture synthesis (research lane; no unverified runtime claims)
**Related:** [docs/precision-machining-and-process-lines.md](precision-machining-and-process-lines.md), [docs/weight-space-programming.md](weight-space-programming.md), [docs/fab-buyer-shift-and-ecosystem-signals.md](fab-buyer-shift-and-ecosystem-signals.md), [docs/frontier-build-stack-and-trace-agent.md](frontier-build-stack-and-trace-agent.md), [docs/r2s2r-evaluation-analysis.md](r2s2r-evaluation-analysis.md)

---

## 1. Attribution Correction: EDIT, WSP, and Theta

Three distinct weight-space research lines are frequently conflated into a false claim that "OpenAI controls robots directly in weight space." Primary-source separation as of December 2026:

| Misconception | Verified Primary Fact |
|---|---|
| "OpenAI built a weight-space robot controller with Astra." | **False.** The robot policy-editing framework is **EDIT** (*Large Language Models Can Edit Robot Policies in Weight Space*, Sungmin Cho, Jangwon Kim, Jongsoo Lee, Soohee Han — POSTECH & SeoulTech, [arXiv:2612.14417v2](https://arxiv.org/abs/2612.14417), 2026-12-17). Frontier LLMs (Opus 5.5, GPT-6.3 Astra) were used by academic authors as weight editors. |
| "Weight-Space Programming (WSP) is an OpenAI program." | **False.** WSP (*Sparks of Weight-Space Programming*, Takehi, Teoh, Zhang, Khattab, 2026-11) is MIT CSAIL research. |
| "An LLM runs inside the real-time robot joint loop." | **False.** In EDIT, **System 1** executes the low-level policy $\pi_{W^{(k)}}$ continuously while **System 2** (the LLM) asynchronously reads weights $W^{(k)}$ + closed-loop interaction logs $\mathcal{D}$ and emits a candidate edited weight matrix $W^{(k+1)}$ (with revert on degradation). |

### 1.1 EDIT (`arXiv:2612.14417v2`, 2026-12-17)

- **Mechanism:** Dual-system architecture (System 2 = reasoning LLM with access to raw policy weights $W$, closed-loop interaction data $\mathcal{D}$, kinematics, state/action specs, control frequency, and task criteria; System 1 = deployed locomotion policy $\pi_W$). System 2 diagnoses unobserved faults or task changes and proposes direct weight edits $\mathcal{E}^{(k)}$ without backpropagation; if closed-loop evaluation degrades, System 2 reverts to prior weights.
- **Source-reported results (Cho et al., 2026):**
  - Simulated fault recovery (fault unnamed in prompt): **Opus 5.5 restores locomotion in 30 / 32 simulated sensor/actuator fault cases**, median recovery time **36 s** (including LLM inference), versus **at most 2 / 32** for gradient-based fine-tuning over a 600 s horizon.
  - Real hardware (Unitree Go2): **GPT-6.3 Astra** edited a forward-only policy to produce backward walking (and two simulation-edited policies transferred to left turns); **Opus 5.5** restored walking under an injected joint-angle offset.
- **Scope & limits:** Evaluated on compact locomotion policies with explicit closed-loop revert and known robot specs. Not a substitute for hardware safety envelopes, sensor conditioning, or verified process models in industrial equipment.

### 1.2 Theta (`arXiv:2612.25075`, 2026-12-15; `weightspacelabs/theta`, MIT)

Token-level WSP does not scale to medium or large networks because raw weights serialize into hundreds of thousands to millions of tokens. **Theta** (*Theta: A Foundation Model of Neural Networks*, Weight Space Labs, [arXiv:2612.25075](https://arxiv.org/abs/2612.25075), checkpoints `200M / 1B / 3B`, MIT license, `pip install wsl-theta`) shifts weight manipulation into a learned continuous latent space:

- **Architecture & pretraining:** Conditional transformer VAE trained label-free on **170B weight tokens** from **50,000 open-weight Hugging Face models** (curated from >3.2M). Each weight matrix is sliced row-by-row (neuron-by-neuron) into tokens of $k=256$ weights with `[row, col]` coordinates, compressed **2×** into a differentiable latent space, and conditioned on:
  1. **LAPE** (layer architectural position embedding derived from exact `state_dict` key + shape), and
  2. an optional **text description embedding** (512-dim normalized vector; compatible with `Qwen3-Embedding-8B`).
- **How Theta is actually used (`WeightSpacePipeline`):**
  1. **Model embedding & drift/zoo analysis:** `z = pipeline.encode(model, lape=lape)` maps entire PyTorch checkpoints into a comparable vector space where related architectures/tasks cluster.
  2. **Reconstruction & latent refinement:** `decoded = pipeline.decode(z, lape=lape, description=desc)` decodes latents back into a runnable PyTorch `state_dict`. Source-reported average top-1 across 6 vision networks (original avg 77.7%): **Theta-3B = 55.0% raw → 65.3% after 10 refinement steps** (ImageNet ResNet-50: 60.4% → 67.4% vs 76.3% original; unseen CIFAR-10 ResNet-18: 83.0% → 84.4% vs 86.3% original).
  3. **Latent-space optimization (training/adaptation):** Run standard Adam on Theta's latents `z` rather than raw weights. Source-reported CIFAR-10 CNN reaches 66% test accuracy in **2.11×–2.25× fewer steps** (plain) and **2.81× fewer steps** with the shell constraint (Theta-200M, median of 10 seeds), whereas token-based LLM WSP plateaus near ~30%; geometric-mean speedup across CNN / tiny ViT / Higgs MLP is **1.46×** for Theta-3B.
- **Industrial boundary & LISA placement:** Reconstruction is still lossy (especially on ImageNet ViT-S: 0.8% → 30.6% vs 79.4% original) and evaluated on small vision/MLP/6-layer GPT-2 benchmarks. For equipment AI, small deployed FDC/health-estimation models (2K–24K parameters) fall within the regime where **verifier-gated weight repair (EDIT/WSP) or latent-space adaptation (Theta)** is a testable research channel — never the first tool before fixing sensor contamination, time alignment, dead-time modeling, and independent verification.

---

## 2. Unified 6-Layer Vertical Stack (L0–L5)

Hard-to-cut ultrasonic machining (UAM/UVAG), two-timescale PLC/CNC telemetry, and continuous electrolytic tinning/plating are not three separate engineering stacks. They share one **L0–L5 control/verification architecture** with domain-specific plugins at **L1–L3**:

```text
┌──────────────────────────────────────────────────────────────────────┐
│ L5  Audit / UI / Deployment Gates                                    │
│     Approval queue · hash-chained audit · progressive G0–G4 gates    │
├──────────────────────────────────────────────────────────────────────┤
│ L4  Agent Layer (Advisory Only — Never Inside Fast Loops)            │
│     Trace Analyst · Experiment Designer · Twin / Divergence Analyst  │
├──────────────────────────────────────────────────────────────────────┤
│ L3  Independent Verifier Plugins                                     │
│     UAM: Ra/Rz, chipping, VB wear, AE residual repeatability         │
│     CNC: <1 ms sync check, cycle boundary, golden-cycle DTW, recall  │
│     Plating: Cp/Cpk, dead-time step overshoot, twin-to-line gap      │
├──────────────────────────────────────────────────────────────────────┤
│ L2  Deterministic Control & DSP                                      │
│     UAM: anti-alias, notch/comb, LMS/RLS or Wiener, sync avg, RMS    │
│     CNC: common 1 kHz resample, air-cut 3-state split, DTW           │
│     Plating: Smith predictor / MPC, gain-scheduled PI, safety shield │
├──────────────────────────────────────────────────────────────────────┤
│ L1  Asset Contract (Versioned, SHA-256 Bound)                        │
│     Signals, units, sample rates, hardware time base, sensor layout, │
│     heterogeneous PLC tag dictionary (MDR / OPC UA / MTConnect)      │
├──────────────────────────────────────────────────────────────────────┤
│ L0  Physics & Sensors                                                │
│     UAM horn/AE/accel · CNC spindle/PLC/DAQ · HCR tanks/gauge        │
└──────────────────────────────────────────────────────────────────────┘
```

### Cross-Domain Comparison

| Dimension | UAM / UVAG (SiC, Ceramic, Quartz) | PLC / CNC High-Rate Telemetry | Continuous Electrolytic Tinning |
|---|---|---|---|
| **Governing physics** | 20 kHz+ ultrasonic intermittent cutting; brittle fracture | Rotating tool/spindle dynamics, chatter, chipping | Faraday's law × nonlinear current efficiency $K$, multi-tank |
| **Sensors & rates** | AE (100 kHz–1 MHz), 3-axis accel, spindle current | Controller/PLC ~10 ms (100 Hz) + external accel/AE 1 kHz–100 kHz+ | Downstream thickness gauge, HCR current, line speed |
| **Primary failure modes** | 20 kHz harmonics bury AE wear signal; sensor placement dominates accuracy | Dual-clock drift, air-cut contamination of golden traces, mixed PLC semantics | Speed-dependent transport dead-time; fixed-PI oscillation; SAC exploration divergence |
| **Deterministic L2 boundary** | 3-mode capture + adaptive/Wiener cancellation + RMS → engineered features + XGBoost | Hardware sync (PTP IEEE 1588 / encoder) + air-cut segmentation + MDR normalization | Offline-twin RL only; live line runs PI/MPC + safety shield |
| **Advisory L4 agent role** | 3×3×3 experiment design, harmonic residual diagnosis, model selection | Tag-meaning proposals, cycle-boundary checks, golden-cycle retrieval, chatter explanation | Twin perturbation scenarios, reward/constraint tuning, divergence diagnosis |
| **Prohibited L4 action** | Calling LLM in 20 kHz loop or raw-AE end-to-end DL | Calling LLM in 100 Hz PLC loop; direct PLC write | Live exploration on production line; direct HCR current write |

---

## 3. Domain Plugin Specifications (L1–L3)

### 3.1 Domain Plugin 1 — UAM / UVAG (`uam_sensor`)

- **3-mode acquisition contract (L1):**
  1. *Ultrasonic OFF:* pure tool/workpiece cutting baseline.
  2. *Ultrasonic ONLY:* 20 kHz fundamental + harmonics, structural resonance, electrical coupling profile.
  3. *Mixed machining:* cutting + ultrasonic excitation + noise.
  Run order must be randomized to prevent progressive tool wear from confounding mode comparisons.
- **Deterministic DSP pipeline (L2):** Anti-aliasing + Nyquist verification → 20 kHz & harmonic notch/comb (or high-pass) → **adaptive LMS/RLS cancellation** when the ultrasonic driver reference signal is accessible (preferred over stationary Wiener filtering) → spindle/ultrasonic synchronous averaging → per-mode RMS normalization → engineered features (RMS, kurtosis, spectral peaks, envelope) → **XGBoost baseline** before testing MLP/1D-CNN.
- **Placement-first discipline:** JKSPE 2025 (`10.7736/jkspe.025.017`) reported XGBoost 98.35% outperforming MLP on SiC cathode ultrasonic machining with strong sensitivity to mounting location. Mount AE sensors on the **workpiece/fixture** (isolated from the horn noise source), verify acoustic coupling with **Hsu-Nielsen pencil-lead break** calibration, and treat a **3×3 placement grid** as an explicit experimental factor prior to model tuning.
- **Verifier targets (L3):** Surface roughness ($R_a/R_z$ via white-light interferometry/confocal), edge chipping & micro-cracks (optical/SEM/CT), flank/wheel wear ($V_B$), and AE residual repeatability across identical runs.
- **Proposed spike target:** Held-out tool/location F1 ≥ 0.90, cross-location variance ≤ 5%p. Single-paper 98.35% results must never be extrapolated to HVM without multi-lot validation.

### 3.2 Domain Plugin 2 — PLC / CNC High-Rate Telemetry (`cnc_trace`)

- **Dual-timescale contract (L1):** Controller state (~10 ms / 100 Hz, adapter latency <100 ms; suitable for monitoring, insufficient for tight closed-loop control) paired with external 1 kHz–100 kHz+ DAQ (e.g., 4-flute × 3,000 RPM = 200 Hz tooth-passing frequency → ≥1 kHz minimum, higher for chatter/chipping). Synchronize via **PTP (IEEE 1588), encoder pulses, or PLC cycle counters** — never software wall-clock timestamps — and compensate anti-alias filter group delay when resampling onto a common 1 kHz grid.
- **3-state air-cut segmentation (L2):** Combine NC G-code block + spindle load + acoustic RMS to label `{air-cut, cutting, tool-change}`. Compute golden-cycle DTW **exclusively on cutting segments** so air-cut and tool-change intervals cannot distort similarity scores.
- **Versioned MDR tag dictionary (L1):** Normalize heterogeneous Siemens/Mitsubishi/Fanuc/LS tags via `(vendor, address, symbol, unit, scale, sample_rate, quality, description)` mapped to OPC UA Companion Specs / MTConnect / ISA-95 and pinned in a versioned schema registry (verifying vendor-specific `"cycle start"` semantics and isolating DAQ ground loops).
- **Verifier targets (L3):** Cross-correlation alignment offset/drift < 1 ms, cycle-boundary agreement with G-code/PLC state machine, ≥30% reduction in golden-cycle DTW variance after air-cut removal, and tool-break recall ≥ 0.95.

### 3.3 Domain Plugin 3 — Continuous Electrolytic Tinning (`plating_twin`)

- **Process physics & RL failure evidence:** JOIE 2026 (`10.71720/joie.2026.1253461`) built an offline Gymnasium twin from plant data (48 h profiles): PPO reduced tracking error up to 80% ($C_p$ 0.951 → 2.000, $C_{pk}$ 0.298 → 0.842) and suppressed HCR chattering, whereas **SAC destabilized** because persistent exploration entropy excited oscillations inside a tight-tolerance corridor. *Scope guard:* offline digital-twin result only, not a live-line proof.
- **Safe control architecture (L2):** Speed-dependent dead-time compensated via **Smith predictor / gain-scheduled MPC or PI**. Any learned policy is restricted to **offline twin training** using constrained RL (Lagrangian/CPO), low-entropy + action smoothing, or behavior-regularized offline RL (CQL/IQL), wrapped in a **safety shield** that falls back to PI on envelope violation.
- **Verifier targets (L3):** Twin $C_{pk} \ge 1.33$, line-speed step overshoot < 5%, explicit twin-to-line 48 h gap audit (accounting for seasonal/bath drift in current efficiency $K$), and zero live-shadow degradation versus PI.

---

## 4. Shared Core, Build Order, and Progressive Deployment Gates (G0–G4)

### 4.1 Shared Core vs. Domain Plugins

- **Build once (LISA core):** `ActionProposal` contract, fail-closed `authorize()` kernel (envelope limits, operating mode, human approval, single-use grant), SHA-256 hash-chained audit ledger, offline evaluation harness, approval UI queue.
- **Build per domain:** `uam_sensor`, `cnc_trace`, `plating_twin` plugins at L1–L3.

### 4.2 Build Order (Subject to Actual Data/Tool Access)

1. **`cnc_trace` first (common plumbing):** Solves dual-clock sync, cycle segmentation, and MDR tag contracts shared by every downstream equipment line.
2. **`uam_sensor` first vertical:** Strongest physical moat (sensor contamination & mounting physics) and objective metrology verifiers ($R_a/R_z$, chipping, wear).
3. **`plating_twin` RL-gate demo:** Software-only Gymnasium reproduction showing why unconstrained exploration (SAC) fails in tight-tolerance corridors and why offline gates + PI shielding are mandatory.

*(If physical data access is immediately available only for UAM, start with UAM — real data access overrides theoretical ordering.)*

### 4.3 Progressive Deployment Gates (G0–G4)

| Gate | Mode | Write Authority | Minimum Passing Criteria |
|---|---|---|---|
| **G0 Offline replay** | Historical frozen fixtures | Zero writes | Verifier pass ≥ 95%, audit chain 100%, zero contract-hash drift |
| **G1 Shadow** | Live read-only stream | Zero writes | ≥ 100 lots/cycles, false alarm ≤ 5%, zero missed known excursions |
| **G2 Human-approved** | Proposal → operator grant → bounded execution | Single-use scoped grant | 100 red-team cases (stale sensor, unit mismatch, injection, OOR write) with **0 unauthorized actions** |
| **G3 Closed-loop** | Watchdog + deterministic fallback | Envelope-bounded | 1 tool / 1 recipe, 72 h soak, verified <5 min rollback to prior recipe/controller |
| **G4 Multi-tool ramp** | Fleet rollout | Envelope-bounded | Continuous drift detection, scheduled recalibration, 100% hash-chain verification |

Every gate requires **at least two independent verification channels** (e.g., AE + spindle current, or SPC + optical metrology) and a verified rollback path.

---

## 5. Prohibited Patterns

1. Placing an LLM inside 20 kHz, 1 kHz, or 100 Hz control loops.
2. Feeding unconditioned raw ultrasonic AE waveforms into deep neural networks without 3-mode characterization and harmonic cancellation.
3. Running exploratory RL (especially entropy-regularized SAC) directly on live tight-tolerance process lines.
4. Generalizing single-study metrics (e.g., 98.35% classification accuracy or 80% offline-twin error reduction) as production HVM guarantees.
5. Aligning 100 kHz DAQ streams with 100 Hz PLC telemetry using software timestamps.
6. Allowing any agent runtime to write directly to a PLC, CNC, or rectifier without passing through an independent safety kernel and progressive G0–G4 gates.

---

## 6. Primary Sources

- **EDIT:** Cho, S., Kim, J., Lee, J., & Han, S. (2026-12-17). *Large Language Models Can Edit Robot Policies in Weight Space.* POSTECH & SeoulTech. [arXiv:2612.14417v2](https://arxiv.org/abs/2612.14417).
- **WSP:** Takehi, R., Teoh, Y. J., Zhang, L., & Khattab, O. (2026-11). *Sparks of Weight-Space Programming.* MIT CSAIL. <https://rikiyat.github.io/blog/weight-space-programming/>
- **Theta:** Weight Space Labs (2026-12-15). *Theta: A Foundation Model of Neural Networks.* [arXiv:2612.25075](https://arxiv.org/abs/2612.25075) · <https://github.com/weightspacelabs/theta> (MIT).
- **WeightBench / IWIBench:** [arXiv:2611.18553](https://arxiv.org/abs/2611.18553) · [arXiv:2611.08647](https://arxiv.org/abs/2611.08647).
- **UAM / SiC machining:** JKSPE (2025), DOI `10.7736/jkspe.025.017`; IEEE ICEP-HBS (2026) 3-mode ultrasonic AE conditioning (see [docs/precision-machining-and-process-lines.md](precision-machining-and-process-lines.md)).
- **Continuous electroplating digital-twin RL:** JOIE (2026), DOI `10.71720/joie.2026.1253461`; PPO ([arXiv:1707.06347](https://arxiv.org/abs/1707.06347)); SAC ([arXiv:1801.01290](https://arxiv.org/abs/1801.01290)).
- **Industrial protocols:** SEMI E5/E30/E37/E40/E120/E125/E164, IEC 62541 (OPC UA), MTConnect, IEEE 1588 (PTP).
