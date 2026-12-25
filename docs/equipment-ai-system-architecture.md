# Equipment AI System Architecture — the integrated view

Status: capstone reference, v1, 2026-12-24. This document integrates the other seven (`autonomous-research-architecture`, `training-methods-map`, `frontier-recipes-and-prior-art`, `prediction-and-world-models`, `secure-deployment-architecture`, `control-hierarchies-and-realtime`, `learned-control-landscape`) into one system: how AI for semiconductor equipment operations is built, validated, deployed, and improved — end to end.

## 1. The whole machine on one page

```
        CUSTOMER FENCE (fab / equipment maker, possibly air-gapped)
┌──────────────────────────────────────────────────────────────────────┐
│ LAYER 0 — UNTOUCHABLE (never in scope)                               │
│   interlocks / SIS (hardwired, independently certified)              │
│   PLC inner control loops (µs–ms)                                    │
│──────────────────────────────────────────────────────────────────────│
│ DEPLOYED INTELLIGENCE — small self-hosted models, customer GPUs      │
│   L1 PdM / RUL / fault detection      (alarm-only, zero actuation)   │
│   L2 endpoint detection, fault classification   (judgment support)   │
│   L3 advisory recipe adjustment       (operator accepts/rejects)     │
│   L4 supervised closed-loop adjust    (envelope-clamped, verified)   │
│──────────────────────────────────────────────────────────────────────│
│ DATA PLANE                                                           │
│   SECS/GEM (E4/E5/E30/E37) — control+events   [open stacks exist]    │
│   EDA/Interface A (E125/E132/E134/E164) — high-speed traces,         │
│      self-describing equipment metadata                              │
│   IDMZ broker — the only path across network zones; inspects,        │
│      minimizes, masks. Shadow logs captured here.                    │
└───────────────────────────────┬──────────────────────────────────────┘
                                 │ evidence bundles + frozen fixtures
                                 │ (governed, customer-approved)
┌───────────────────────────────▼──────────────────────────────────────┐
│ RESEARCH / TRAINING LOOP (LISA)                                      │
│   tracegen — multi-component fault-injection simulation,             │
│              EDA-shaped traces, agentic action layer                 │
│   physics oracle ladder — rolling-origin (PdM) → multiscale sim      │
│              (endpoint/R2R) → TCAD-bridge (outcomes, later)          │
│   RLVR loop + recursion driver — regression-gated promotion,         │
│              hash-chained evidence, contamination guard              │
│   frozen benchmark suites — solver never sees expectations           │
└──────────────────────────────────────────────────────────────────────┘

        PROMOTION PIPELINE (the validation cascade, both directions)
   sim-validated → HIL → shadow → advisory → supervised actuation
   a model never skips a step; evidence from each step ships with it
```

## 2. Design commitments

**1. Safety is architectural, not behavioral.** The model is never asked to be safe; the layers it cannot reach are what keep people safe. Interlocks/SIS are hardwired and independently certified (IEC 61508/61511 pattern). ML outputs in L4 pass through the same operating-envelope clamps as any human input — the solver-verified envelope check is a hard gate in the actuation path, not a training objective. This is what makes the system deployable at all: the customer evaluates a component that *cannot* bypass protection, not one that *promises not to*.

**2. The validation cascade is the promotion pipeline, and its evidence is a product artifact.** sim → HIL → shadow → advisory → supervised. Shadow mode is the pivotal stage: the model runs on live data with outputs disconnected, and months of "what the model would have done" vs. what actually happened are logged. Those logs are simultaneously (a) the customer's trust evidence, (b) frozen fixtures for regression, and (c) training data for the next round. One artifact, three jobs.

**3. Small self-hosted models inside the fence; big models optional and never in the loop.** Deployment reality (air-gap doc) and control reality (hierarchy doc) converge on the same shape: compact domain-specialized models on customer hardware, at supervisory timescales (seconds–minutes per wafer/lot/recipe decision — slow enough for solver verification). Frontier-scale API models may assist non-realtime analysis in restricted-API environments, but the actuation path is local, small, and verifiable.

**4. Standards-first data plane.** Consume SECS/GEM open stacks (pysemisecs, secsgem, secs4rs) — never reimplement. Trace formats follow EDA/Interface A shape (self-describing metadata) rather than invented schemas. This is what makes artifacts portable across customers and what makes the research-side fixtures representative of deployment data. The agent-facing interface layer above this substrate now has a candidate standard — Anthropic/Janelia/Arm's Model Hardware Standard; positions and watch items in `model-hardware-standard.md`.

**5. Training and evaluation are oracle-native.** Every capability layer has a distinct oracle cost (prediction/world-model doc): rolling-origin forecasting for PdM is nearly free; endpoint/R2R judgment uses multiscale simulation (the CFD+kMC pattern validated in the literature); process-outcome prediction waits for the TCAD bridge. Models are trained against oracles, selected by regression gates on frozen suites, and the evidence chain is part of the shipped artifact.

## 3. Layer-by-layer: what the product actually is

| Layer | Task examples | Oracle / evidence source | Actuation risk | Validation burden |
|---|---|---|---|---|
| L1 PdM/RUL | fault detection & classification on multivariate traces; remaining-useful-life estimation | rolling-origin forecast scoring; tracegen fault injection; ESC-Fault-style benchmarks as external reference | none — alarms only | sim + shadow |
| L2 Judgment | endpoint detection from pressure/RF traces; fault-class triage | simulation with free labels (sim knows the endpoint); labeled shadow outcomes | none — decision support | sim + shadow |
| L3 Advisory | recipe/parameter adjustment suggestions within operating envelope | solver verification of envelope/interlock satisfaction; operator accept/reject rates | indirect — human in loop | + months advisory logs |
| L4 Supervised | closed-loop R2R correction, per-run recipe adjustment | solver gate in-line (every action envelope-checked); outcome tracking per wafer/lot | bounded — clamped | full cascade, narrow initial envelope, widening only on evidence |

Entry order is L1 → L4: each layer's deployment generates the trust evidence and the data that unlocks the next.

## 4. The research-side machine (how models get made)

```
tracegen (oracle engine)
  multi-component fault injection — ESC, RF match, MFC, gas/vacuum, chamber
  EDA-shaped output · agentic action space (inspect/adjust/schedule/replace)
  differentiation from ESC-Fault: environment with actions+outcomes,
  not a static diagnosis dataset
        │
        ▼
environment packs (verifiers-gym style)
  task distribution with structural variation — not parameter scaling alone
  (BeamPERL warning: template memorization under exact reward;
   generalization measured per axis, checkpoint selection is validation)
        │
        ▼
RLVR training — small open-weight bases, curriculum as arms race,
  grader sandboxed, held-outs hidden until submission,
  no direct CoT optimization pressure            (frontier-recipes doc)
        │
        ▼
regression gate on frozen suites — pass^k vs incumbent,
  contamination-checked, evidence hash-chained   (implemented, PR #41)
        │
        ▼
candidate model + evidence bundle → shadow deployment → cascade
```

The recursive loop (promoted checkpoint becomes next incumbent) is implemented infrastructure, not a plan. What the equipment domain adds is the oracle engine and the deployment cascade feeding real shadow evidence back into training.

## 5. Differentiation memo (post-prior-art)

ESC-Fault (single-component static diagnosis benchmark), MIMAC-2026 (fab-logistics gym), and the SECS/GEM open stacks exist. What remains unoccupied — the LeRobot-shaped hole in this industry — is the *integrated equipment-level substrate*: multi-component, action-oriented, verification-gated, standard-shaped. LISA's tracegen + environment packs + evidence infrastructure is exactly that shape. The fab-logistics layer (MIMAC) is a future integration target, not a competitor.

## 6. Build order (current)

1. CUDA-capable torch environment (training groundwork).
2. Issue #42 — RK4 energy drift root-cause fix (do not weaken tolerance).
3. Issue #39 slice 1 — tracegen: FDC literature collection → three equipment fault signatures → frozen fixture generation, EDA-shaped, multi-component, per the prior-art differentiation comment on the issue.
4. First environment pack: L1/L2 judgment tasks (fault detection, endpoint detection) with verifiable scoring.
5. Baseline artifact: frontier model vs. trained small model on the frozen suite — the machine-checked evidence artifact.
