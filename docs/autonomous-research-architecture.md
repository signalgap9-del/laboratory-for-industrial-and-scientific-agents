# Autonomous Research Architecture — Design Document

Status: design, v1. Date: 2026-12-24. Author: signalgap9.
Scope: how LISA evolves from a verification control plane into a system that conducts research with minimal human intervention — and which components are built, adopted, or rejected.

## 1. The autonomy ladder

"Recursive self-improvement" is not one loop. It is a stack of loops, each with its own improvement substrate and its own gate. Confusing them is why most self-improvement demos are theater: they improve layer N while claiming layer N+2.

| Level | What improves | Gate | Status in LISA |
|---|---|---|---|
| L0 — behavior | solver outputs on a fixed task set | verifier pass^k on held-out tasks | **exists** (training loop + recursion driver) |
| L1 — weights | model parameters via post-training on verified traces | strict-improvement regression gate, contamination-checked | wired, mock backends; real backend ports exist |
| L2 — curriculum | the task distribution itself: the system generates harder tasks it cannot yet solve | oracle must be free at generation time (see section 3) | **not built — the missing middle** |
| L3 — harness | solver scaffolding: tools, prompts, decomposition strategies | same oracle, A/B against incumbent harness on frozen suite | not built |
| L4 — architecture | model structure: recurrence, memory, depth allocation | compute-matched comparison protocol (see section 5) | not built |

The design claim: autonomy is achieved bottom-up. Each layer's gate is mechanical, so no layer requires human judgment to iterate. Human intervention concentrates where it cannot be eliminated — choosing which domain is worth researching and how much risk is acceptable. Published industry data (late 2026) is consistent: frontier labs automate execution almost fully while decision-tasks remain predominantly human.

## 2. The research loop, structurally

```
propose hypothesis (agent, seeded by failure analysis of the incumbent)
    -> design experiment (agent, constrained to oracle-bearing tasks)
    -> execute (training/eval backends, real compute)
    -> measure (verifiers, never the solver's own judgment)
    -> gate decision (strict improvement or discard — mechanical)
    -> record (hash-chained evidence, replayable)
    -> next round seeded by what the evidence shows
```

Two properties make this a research loop rather than a training pipeline:

1. **The hypothesis generator reads failure evidence.** What gets tried next is a function of measured failures, not a fixed script. This is the property that removes the human from the iteration loop.
2. **Every artifact is content-addressed.** Any claim any round makes can be replayed offline by a third party without trusting the system that produced it.

## 3. The oracle-first curriculum principle

The hardest sub-problem in autonomous research is not generation, it is scoring. A system that assigns itself tasks it cannot objectively score is writing fiction. Therefore:

**Tasks may only be generated in domains where the oracle is free at generation time.**

Oracle-bearing generation methods, ordered by cost of ground truth:

- **Inverse construction** (free): generate the answer first, construct the problem around it. A trace with an injected fault is generated fault-first — the label is the injection record. A parity instance is its own label. A CAD scene constructed from a satisfying constraint assignment has correctness by construction.
- **Solver disagreement** (cheap): two independent verifiers disagreeing flags instances worth keeping.
- **Physics simulation** (moderate): the simulator is the oracle; the task is inverse (infer inputs from outputs).
- **Human judgment** (unaffordable at loop speed): excluded from the iteration loop by design.

This is why the semiconductor-equipment domain pack starts with synthetic trace generation: not because real traces are unavailable in principle, but because synthetic generation is the only mode where ground truth is structurally free and contamination is controllable.

## 4. Component decisions — what the autonomous lab runs on

Decisions, not a survey. Rejected alternatives are named once and dropped.

| Layer | Decision | Rationale and rejections |
|---|---|---|
| Experiment record of truth | **LISA evidence chain** (hash-linked, content-addressed, replayable) | The canonical record is proof-bearing. No SaaS tracker can be the source of truth because none carries verification evidence. |
| Measurement and aggregation | **DuckDB over the evidence store** (parquet/JSONL exports of verdict-level records; SQL aggregation; zero server processes) | The data model is eval-first: the first-class object is the per-sample verifier verdict, and scalars are aggregates over it — the inverse of classic-ML experiment trackers, which are run-first and treat evaluation detail as an artifact blob. Frontier-lab public reporting (automation-level measurement, per-task autonomy rates) implies custom eval warehouses of exactly this shape; no frontier lab runs LLM research on classic experiment trackers. Rejected: MLflow (run-centric data model from the classic-ML era — wrong shape, plus a server process a one-person lab does not need); W&B (same shape, plus SaaS/offline violation). MLflow is demoted to optional: adopt only if artifact-management pain actually appears, which the evidence store already covers. |
| Training framework | **torchtitan for the model track; verifiers-format environments for the RL track** | torchtitan is the PyTorch-native clean-room large-scale stack (pretraining to RL in one readable codebase, composable FSDP2/TP/PP/CP/EP, frontier model implementations) — the hackable substrate the open frontier actually uses. The RL post-training track does not roll its own framework: it targets the open ecosystem — verifiers-library environments trainable through prime-rl, verl, TRL/OpenEnv. Plain PyTorch remains for small architecture experiments only. Rejected: Lightning, JAX, and any bespoke training framework — the open stack is ahead of anything a one-person lab writes. |
| Compute | **Local for development; hosted training platforms for scale** | The barrier that used to reserve frontier post-training for labs is gone: Prime Intellect Model Factory and peers run hosted RL per GPU-hour on configs you submit. Development and oracle validation stay local and offline; scale runs go through the backend port abstraction to hosted or decentralized compute. No vendor SDK in core. |
| Research models | **Two-track**: (a) scratch-trained small models (1M-100M) for architecture research where algorithmic oracles are exact; (b) open-weight base models (Qwen/Llama-class) for domain post-training where the substrate is behavior, not architecture | The tracks must not share claims: architecture results at 10M params say nothing about 10B, and the document trail must never imply otherwise. |
| Experiment config | **Existing LISA YAML spec pattern, extended** | Rejected: Hydra (a second config system inside a repo that already has one is fragmentation). |
| HPO / experiment proposal | **Optuna for mechanical HPO; the research-agent layer for structural proposals** | Optuna searches numerical hyperparameters. It cannot propose "add recurrence" — that is the hypothesis generator's job. The two must not be conflated. |
| Job queue | **Embedded SQLite queue inside the loop driver** | Rejected: Redis/Celery (operational overhead with zero benefit at single-node scale). |
| Artifact storage | **LISA content-addressed store** (`lisa sync`, S3-compatible later) | Rejected: DVC (duplicates what evidence hashing already does). |
| Hardware safety boundary | **Unchanged**: no production mutation, no real equipment control. Autonomy stops at simulation and offline validation | Non-negotiable product boundary. |

## 5. The architecture-research track, honestly scoped

Loop/recurrent-depth transformers are architecturally interesting for agentic systems for one precise reason: recurrence is iterative refinement implemented inside the weights. An agent is iterative refinement implemented outside them. A model that allocates more recurrence to harder inputs is a native verify-and-revise machine — if adaptive halting can be trained stably, which published evidence says is still open.

Protocol for architecture claims (adopted as a hard rule for this track):

1. **Compute-matched baselines** — a recurrent variant is only ever compared against a non-recurrent baseline at equal FLOPs, not equal parameters. Most published recurrence results fail this control; ours will not.
2. **Length generalization as the primary oracle** — parity, permutation tracking, modular arithmetic: exact-match scoring, train short, evaluate long. These oracles are free and unforgiving.
3. **Fixed iteration count first, adaptive halting second** — halting is a research result, not a starting assumption.
4. **Scale honesty** — results at 10M parameters are stated as results at 10M parameters.

Near-term literature anchors for implementation (dated, primary): SpiralFormer (EMNLP 2026, multi-resolution recursion), Recurrent Looped Transformer (arXiv 2610.07591, length-generalizing state tracking), depth-recurrent KV-sharing work (arXiv 2611.19446). Implementations must cite per the repo's verified-literature rule.

## 5b. Strategic position: the environment foundry

Late-2026 reality check of the open frontier, because it changes what this project is:

- RL post-training is now a distributed system with standardized seams — rollout engines, trainers, and **environment/reward services as separate HTTP services** (OpenEnv: a Gymnasium-style contract over HTTP; thousands of environments already published under that tag).
- Open frameworks (prime-rl, verl, slime, AReaL, SkyRL, torchtitan/TitanRL) replicate everything the labs do *except* what the labs actually keep as moats: the environments, the task data, and the compute. Compute is now rentable. Which leaves exactly one scarce asset in the open ecosystem: **high-quality verifiable environments in domains that are not math/code/games.**
- The existing environment hubs are saturated with math, coding, games, search, and tool-use. Industrial, physical, and scientific domains with machine-checkable oracles — equipment operations, engineering geometry, physics-constrained reasoning — are effectively unpopulated.
- Frontier labs pay external environment builders for exactly this scarcity; their published post-training criteria are real-world context, verifiable rubrics, and fast iteration.

Consequence: LISA's domain packs are not internal test fixtures. They are **products** — verifiers-format, OpenEnv-compatible environments with physics/standards-backed oracles and replayable evidence, publishable to the open hubs. The differentiation inside that ecosystem is precisely what the hubs lack: oracles that are proofs rather than LLM-judge scores. The foundry that mints them is small; what it mints plugs into thousand-GPU training runs other people pay for.

## 6. What remains human, by design

- **Domain selection** — which problems are worth the oracle-investment. Equipment operations, CAD, scientific inference: chosen by the human, because value judgment is not mechanizable.
- **Risk appetite** — how much compute, how much autonomy in real environments.
- **Publication and representation** — what is claimed publicly. Measured-claims discipline is a human signature.

Everything else iterates without approval, because every iteration decision is a comparison of numbers produced by independent verifiers.

## 7. Build order

1. Real training backend end-to-end on an algorithmic-oracle task (parity/length generalization) — replaces mock in one vertical slice. Prerequisite: CUDA-capable torch. In parallel: a verifiers-format export shim, so every LISA fixture suite is consumable by the open RL ecosystem from day one.
2. Curriculum generator v1 — inverse-construction tasks in the infra-config domain, oracle-by-construction, contamination-checked against golden suites.
3. Hypothesis generator v1 — failure-evidence analysis feeding experiment proposals, initially template-constrained, mechanically gated.
4. Harness A/B layer (L3) — only after 1-3 produce a clean recursive round trip.
5. Architecture track (L4) — parallel literature implementation, small scale, under the section-5 protocol.
