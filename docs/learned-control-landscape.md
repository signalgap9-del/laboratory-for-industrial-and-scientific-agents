# Learned Control in the Wild — semiconductor equipment literature and the open robot-learning stack

Status: reference, v1. Verified 2026-12-24. Companion to `control-hierarchies-and-realtime.md`.
Question: is learned control actually being tried in semiconductor equipment, and what open models/training methods exist for embodied control?

## 1. Learned control in semiconductor equipment: what is actually being tried

Yes — but in precisely the limited roles the hierarchy predicts. The literature (primary sources):

| Work | What ML does | What it does NOT do |
|---|---|---|
| ALE endpoint control, transformer on pressure profiles (Digital Chemical Engineering, Dec 2024; ECC 2025 follow-up) | Real-time endpoint detection — a transformer reads variable-length pressure time-series and decides when the etch is complete; dynamically adjusts half-cycle process times. Outperforms EWMA R2R controllers in misprocess rate | Does not touch the inner plasma/RF control loops. And critically: training data comes from **CFD + kinetic Monte Carlo multiscale simulation**, not production tools |
| ML-based R2R control, spatial thermal ALE reactor (Computers & Chemical Engineering, 2022) | Supervisory recipe correction per run | Inner-loop control unchanged |
| DRL-assisted extended state observer for R2R (Trans. Inst. Measurement & Control, 2024) — validated on DRIE | A TD3 agent adaptively sets observer gains for disturbance rejection — ML tunes the classical controller's parameters rather than replacing it | The stabilizing control law remains the classical ESO; the neural net never actuates directly |

Pattern across all three: **ML enters at endpoint judgment, run-to-run correction, and controller-gain adaptation — never at the actuation loop.** The user's instinct is correct: equipment is too dangerous and too certified for end-to-end learned control, and nobody serious attempts it. But the supervisory/judgment layers are actively being eaten.

Second pattern, equally important: **the training data in the strongest work is simulation-generated** (CFD+kMC). The oracle-by-simulation strategy that this repository is built on is already the validated method in this exact domain — not a speculative bet.

## 2. The open robot-learning stack, mapped (December 2026)

The ecosystem layers and owners (per AY-Robots ecosystem analysis and project docs — verified live):

| Project | Publisher | What it is | License | Key facts |
|---|---|---|---|---|
| **LeRobot** | Hugging Face | The substrate: robot drivers, teleop devices, dataset format, ~20 policy implementations, train/eval CLIs | Apache 2.0 | v0.6.x, everything plugs into this |
| **openpi** (pi0, pi0-FAST, pi0.5) | Physical Intelligence | VLA models + training/serving code; base checkpoints pretrained on 10k+ robot hours | Apache 2.0 code; weights under Gemma terms | pi0: 3.3B flow-matching VLA; pi0-FAST: autoregressive with FAST action tokenizer. Newer pi0.7 is API-only — the frontier-closing pattern again |
| **GR00T N1 series** (NVIDIA Isaac) | NVIDIA | Reference implementation + ONNX/TensorRT/Jetson deployment path | N1.7: NVIDIA Open Model License — **commercial use allowed**; earlier versions non-commercial | N1.7: 3B, trained on 21.6M data points incl. 20k hours human video |
| **SmolVLA** | Hugging Face | 450M lightweight VLA for fine-tuning | Apache 2.0 | Fine-tune: 20k steps ≈ **4 hours on a single A100** — individual-scale training is real |
| **OpenVLA / OpenVLA-OFT** | Stanford-led | 7B VLA trained on 970k Open X-Embodiment episodes | MIT code | The academic baseline |
| **Open X-Embodiment** | 21-institution collaboration | Pooled cross-robot dataset in RLDS format | CC-BY 4.0 | The data commons |
| **ACT / ALOHA** | Stanford | Original action-chunking reference design | Apache 2.0 | No base model — the design pattern, not a product |

## 3. How these models are actually trained

- **Imitation learning dominates**: behavior cloning on teleoperated demonstrations. Scale reference: SmolVLA's own guidance is ~50 episodes per task variation as a starting point — the data threshold for a narrow skill is shockingly low; generality is what costs 10k+ hours.
- **Action representation is the active design axis**: continuous flow-matching heads (pi0, GR00T, SmolVLA) vs. autoregressive discrete action tokens (FAST tokenizer in pi0-FAST, OpenVLA). Action chunks in both cases — the temporal amortization trick documented in `control-hierarchies-and-realtime.md`.
- **Base model + fine-tune is the workflow**: pretrained general checkpoint, then adaptation to a specific robot/task. Nobody trains from scratch.
- **RL is the minority path** in real-robot training (sim-to-real cost, safety); the frontier interest is in scaling demonstration data and pretraining, with RL appearing mostly in simulation.
- Deployment path is standardized: ONNX/TensorRT export, Jetson-class edge hardware — matching the control-hierarchy constraint that inference must fit a latency budget.

## 4. LISA positioning implications

1. The equipment-control literature validates the supervisory-layer thesis: the entry points being eaten first (endpoint detection, R2R correction, gain adaptation) are exactly the layers where verification gates are affordable. This is the domain pack's natural scope.
2. The open robot-learning stack is a methodological template worth copying structurally: a LeRobot-like substrate (drivers, format, policy zoo, train/eval CLI) is what the industrial-equipment world **does not have** — equipment data formats are proprietary and per-vendor. An open equipment-operations substrate would be the LeRobot-shaped hole in this domain.
3. The 50-episode data threshold for narrow skills matters commercially: customer-specific adaptation of equipment models is cheap enough to be a deployment step, not a research project.
4. License map for any robotics-adjacent work: GR00T N1.7 is the only commercial-clear foundation option; pi-weights carry Gemma terms; everything else needs per-checkpoint review. Recorded here so it is never rediscovered.

## 5. Late-breaking evidence: INTACT-zero (RoboParty Lab, December 2026)

Zero-shot sim-to-real manipulation with a ~18M-parameter policy (roboparty.github.io/INTACT-Zero). Verified claims from the project page:

- Trained **purely in simulation from scratch** — no pretraining, no real-world data, 500–1,000 simulation trajectories per task
- Deployed **zero-shot** onto physical robots for contact-rich tasks: bimanual Rubik's cube face turns, upright marker insertion, AirPods case insertion, letter-block arrangement
- **~5 ms inference latency on a consumer RTX 5060** — no datacenter hardware anywhere in the loop
- Single co-trained policy executes three tasks in one continuous uncut take (06:42)
- Evidence culture worth copying: the project page is an **archive of uncut full-length rollouts** (19–20 minute unedited takes) rather than curated highlights — the evidence artifact is the publication

Why this matters for LISA, stated precisely:

1. It is the strongest external data point for the simulation-oracle thesis: zero-shot transfer with sim-only training means the sim was accurate enough that no real correction was needed at all — for contact-rich manipulation, a physically harder problem class than equipment supervisory control.
2. The model-size data point (18M, 5 ms, consumer GPU) extends the control-hierarchy thesis to its extreme: the executing layer does not merely tolerate small models, it is increasingly *defined by* them.
3. The data cost keeps collapsing: 500–1,000 sim trajectories per task here, ~50 real episodes for SmolVLA-class fine-tuning. For equipment operations, this supports the tracegen bet — a good enough simulator is the entire data problem.
4. Caveats honestly recorded: single-lab demo page, no peer-reviewed method disclosure yet, domain randomization and sim construction details unknown. Adopt the direction of evidence, not the specific numbers, until a method paper appears.
