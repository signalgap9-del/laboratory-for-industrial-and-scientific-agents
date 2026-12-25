# Control Hierarchies and Real-Time Constraints — how learned models actually control physical systems

Status: reference, v1. Date: 2026-12-24.
Question answered: how can neural models control physical systems when inference takes far longer than control-loop periods? The answer is architectural, and it determines where AI can and cannot sit in industrial equipment.

## 1. The frequency ladder — control is layered, and each layer has different rules

| Layer | Timescale | What runs there | Can a neural model sit here? |
|---|---|---|---|
| Inner servo/safety loops | microseconds–milliseconds | PLC, FPGA, DSP, hardwired interlocks, PID | **No — and never.** Hard real-time and safety certification requirements are non-negotiable. Software verification ends where hardware safety begins. |
| Fast control policy | 10-500 Hz | small compiled networks, or classical controllers | Yes — this is where learned policies live, using the tricks in section 2 |
| Slow planner / supervisory | 0.1-2 Hz | VLA models, task reasoning, setpoint optimization | Yes — the natural home of large learned models on-premise |
| Frontier API reasoning | seconds per call | cloud models | Supervisory/advisory only, and only where data policy permits |

The decisive evidence as of late 2026 (NVIDIA SRL "Astranomy" study): a frontier general model used directly as a robot policy averages **18.6 seconds per inference call** — orders of magnitude too slow for control. The same study's three-role comparison measured: Direct Policy 66.3%, Agentic Policy (persistent agent session) 74.8% at ~31M tokens/$36 per episode, Orchestrated Policy — frontier model as monitor delegating execution to a small robot foundation model — 66.5%. The conclusion the field is converging on: **frontier models supervise; small on-device models execute.** Expert consensus quoted in coverage: small models on the robot's own computer remain structurally necessary — latency and connectivity make the alternative impossible.

## 2. How small models achieve control rates — the actual tricks

Millisecond-scale effective control is never achieved by running inference every millisecond. It is achieved by architecture:

1. **Action chunking** — the model outputs a *sequence* of future actions in one inference (the ACT lineage). The chunk executes open-loop while the next inference runs. Inference at 5 Hz producing 50-step chunks yields effective control at 250 Hz. This is the single most important trick in modern robot learning.
2. **Compilation and quantization** — TensorRT/ONNX export, int8/fp8 quantization. Small networks (millions to hundreds of millions of parameters) hit 100+ Hz on edge GPUs after compilation. Model size is chosen for the latency budget, not vice versa.
3. **Trajectory output instead of actions** — diffusion policies and their successors output multi-step trajectories, amortizing inference over time the same way chunking does.
4. **The inner loop stays classical** — the learned policy writes setpoints and references; PID and hardwired logic stabilize the plant at kilohertz underneath. Learned control is supervisory even at its fastest.

## 3. Why semiconductor equipment is the easy case, not the hard case

Equipment control is layered the same way, and has been for decades — the APC (advanced process control) hierarchy:

- Inner tool control: PLC/real-time controllers, microseconds to milliseconds — untouchable, correctly.
- Run-to-run (R2R) and supervisory control: **per-wafer, per-lot, per-recipe timescales — seconds to minutes**.

The implication: the layer where AI enters equipment operations is *naturally slow*. There is no millisecond problem to solve — recipe adjustment, fault response, maintenance scheduling, and parameter optimization all live at the supervisory timescale where even careful verification pipelines fit comfortably. Real-time control expertise is needed only to know what must never be touched, not to compete with it.

## 4. Verification placement follows the hierarchy

Each layer has its own correctness regime, and confusing them is how systems get hurt:

- Inner loop: hardwired interlocks, certified logic. Verification is hardware design and certification, not software.
- Fast learned policy: validation against simulators and recorded trajectories before deployment; envelope constraints enforced outside the model.
- Supervisory AI: solver-checked adjustments against operating envelopes and interlock constraints — the exact pattern this repository implements. Verification cost is affordable because the timescale is slow.
- Frontier reasoning: advisory outputs treated as proposals, never as actions, gated through the same verification as any solver output.

## 5. LISA consequences

- The agent architectures LISA studies are supervisory-layer systems. No design element may target inner-loop replacement.
- The multi-agent orchestration question has a concrete physical analog: the orchestrated-policy pattern (large model monitors, small model executes) is the correct template — mirrors the harness design where strong models plan and verified fast components act.
- Action chunking has a software analog worth noting: agents that emit batches of pre-verified actions amortize verification cost the same way chunks amortize inference.

## External evidence: InSpatio-R2S2R (2026-12-25)

Measured support from the strongest public comparison available: in R2S2R's real-robot evaluation, a training-free controller written by a coding agent matched a learned 18M world-model policy in-distribution (81.8% vs 80.7%) and beat it under environment shift (59.1% vs 43.2%). Reproduced CPU-only: both public MuJoCo pipelines pass their acceptance gates end-to-end. Full analysis and scope boundaries: [r2s2r-evaluation-analysis.md](r2s2r-evaluation-analysis.md). Implication for this document's hierarchy: deterministic/agent-authored control is the default; learned components must beat that baseline to earn a place in the loop.
