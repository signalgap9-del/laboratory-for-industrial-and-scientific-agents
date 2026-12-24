# Training Methods Map — what the autonomous lab adopts, and why

Status: reference, v1. Date: 2026-12-24. Companion to `autonomous-research-architecture.md`.
Rule: every method entry names its adoption decision inside LISA and traces to dated primary sources. This document is revised when the ecosystem moves — entries carry their verification date.

## 1. The post-training pipeline, as of late 2026

| Method | What it is | LISA decision |
|---|---|---|
| SFT on verified traces | Supervised fine-tuning on behavior that passed independent verification | **Adopted — the loop's first stage.** LISA's dataset builder already produces verification-filtered positive traces; only oracle-passing behavior may enter SFT data. |
| Correction/preference pairs | Failed attempts paired against corrected or verified successes | **Adopted.** Already produced by the loop as correction examples; consumable as DPO-style preference data or correction SFT. |
| RL with verifiable rewards (RLVR) | Reward = machine check (exact match, test pass, oracle verdict), never a model's opinion | **The core bet.** This is the only reward regime compatible with LISA's evidence discipline. LLM-judge rewards are excluded from training signals — usable for diagnostics only. |
| GRPO-family policy optimization | Group-relative advantage estimation, no value network; the method that powered the open reasoning wave | **Adopted as the default RL algorithm** — implemented in verl/prime-rl/TRL; not re-implemented locally. |
| Async agentic RL | Rollouts execute multi-step environment interactions while training proceeds, with explicit staleness bounds | **Adopted via prime-rl/verl** — the shape of the production loop at scale. Key systems insight: numeric mismatch between rollout engine and trainer can collapse long runs; bitwise-matched or mismatch-logged kernels are a hard requirement, not an optimization. |
| Distillation | Compress a strong teacher into a smaller student on verified outputs | **Adopted selectively.** Distillation is legitimate when the training data is oracle-verified outputs — then the student inherits measured behavior, not vibes. Unverified teacher outputs are rejected as training data. |
| Curriculum learning | Task difficulty sequenced against measured capability | **Adopted — and it is L2 in the autonomy ladder.** Constraint: curriculum generation only in oracle-free-at-generation-time domains (see architecture doc section 3). |

Primary anchors: DeepSeekMath (GRPO, arXiv 2402.03300, 2024); DeepSeek-R1 (RL-first reasoning emergence, arXiv 2501.12948, 2025); RL-environment layer survey (Hugging Face blog, "One sandbox per rollout", 2026); RL post-training systems review (vincentzed.com, Nov 2026).

## 2. Optimizers

| Method | Note | Decision |
|---|---|---|
| AdamW | The incumbent default. Nothing wrong with it at small scale. | Baseline for all experiments. |
| Muon | Momentum orthogonalized by Newton-Schulz iteration; emerged from the modded-nanogpt speedrun scene (Keller Jordan et al., 2024-2025), now validated up to multi-billion scale in open reproductions | **Adopted as the challenger** — every architecture experiment runs both optimizers when compute permits; adoption evidence accumulates in the experiment record rather than by fiat. |

The speedrun scene itself is adopted as methodology for the small-model track: tiny models, exact oracles, iteration measured in minutes, results reproducible by anyone. Individual researchers have repeatedly moved the frontier from this scene — scale is not the entry ticket to methods research.

## 3. Framework mapping — which tool for which job

| Job | Tool | Why |
|---|---|---|
| Large-scale training research (model track) | **torchtitan** | PyTorch-native, composable parallelism (FSDP2/TP/PP/CP/EP), frontier architectures (DeepSeek/Qwen/Kimi/Llama) implemented in the open, TitanRL carries the same definitions into RL with bitwise-reproducible generation. |
| RL post-training at scale | **prime-rl** (primary), verl (alternate) | Fully async pipelines with staleness bounds, verifiers-format environments plug in directly, hosted-training path exists for clusterless scale. |
| Small/fast experiments | **plain PyTorch, nanogpt-speedrun style** | Iteration speed beats infrastructure at 1M-100M scale. |
| Environment format | **verifiers library + OpenEnv contract** | The interoperability standard the ecosystem converged on (Gymnasium-style reset/step/state over HTTP). LISA domain packs ship in this format — this is the distribution channel. |
| Sandboxing at scale | Adopt nothing yet — hosted platforms absorb it. Moonshot's AgentEnv (open-sourced distributed sandbox layer with snapshot/resume/fork) is the reference design if a self-hosted sandbox tier ever becomes necessary | Sandbox infrastructure is a market (Modal, E2B); build only if measurement shows the hosted path blocking the loop. |

## 4. What LISA does not do

- No bespoke RL framework. The open stack is ahead of anything writable solo; contribution surface is environments and oracles, not trainers.
- No LLM-judge reward in any training signal. Judges are diagnostics, never optimization targets — reward hacking a judge is the default failure mode of the field.
- No unverified distillation data. Teacher outputs enter training only through oracle filters.
- No capability claims across scales. A 10M-parameter architecture result is a 10M-parameter result.

## 5. The narrow-domain thesis, restated in training terms

General capability is a function of scale, so small models do not beat frontier models generally. They can beat them **on narrow verified distributions**: a model post-trained intensely on a domain's RLVR environments outperforms generalists on that distribution, and because the domain is oracle-verified, the win is provable rather than claimed. The production sequence: build oracle-dense environments, post-train open-weight bases against them, publish the evidence chain. The environments are the product; the specialized models are the demonstration that the environments work.
