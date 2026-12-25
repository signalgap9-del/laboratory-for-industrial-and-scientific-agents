# JEPA and latent-space prediction architectures — study notes and LISA fit

Status: reference, v1. Verified against primary sources 2026-12-24. Companion to `prediction-and-world-models.md` and `control-hierarchies-and-realtime.md`. Feeds the environment-induced architecture research track.

## 1. The core idea, precisely

JEPA (Joint Embedding Predictive Architecture, LeCun's line): predict in **representation space, not input space**. An encoder maps input x to embedding h; a predictor forecasts the embedding of a future/masked part from the embedding of the visible part; the loss is in embedding space. No reconstruction of raw input — that is the whole point.

Why this matters physically: raw sensor/video data carries enormous unpredictable detail (noise, irrelevant micro-variation). A generative model is forced to spend capacity modeling noise; a JEPA model only needs to capture the *predictable structure* — which in physical systems is exactly the dynamics. The noise is unpredictable in any space, so it costs nothing in latent-prediction loss. This is the architectural expression of "learn the physics, ignore the noise."

Anti-collapse is the central training problem (if embeddings collapse to constant, prediction is trivial). Solved via VICReg-style variance/invariance/covariance regularization or stop-gradient asymmetric encoders. Any implementation must state its anti-collapse mechanism explicitly.

## 2. Verified evidence points (primary sources, December 2026)

**V-JEPA 2 / V-JEPA 2-AC (Meta, arXiv 2506.09985)** — the control-relevant template:
- Action-free video encoder pretrained on 1M+ hours of internet video
- Then a small **latent action-conditioned world model** post-trained on **less than 62 hours of unlabeled robot video** (Droid dataset)
- Deployed **zero-shot on Franka arms in two different labs** — pick-and-place via planning with image goals, **no robot-specific data collection, no task-specific training, no reward**
- Control loop is **model-predictive control in latent space**: the planner rolls out candidate action sequences through the latent world model and picks the best — no policy network in the classic sense
- V-JEPA 2.1 (arXiv 2603.14482) extends dense-feature quality

**Time-series JEPA family — this is equipment-trace territory directly:**
- **CHARM** (PMLR 2026): channel-aware multivariate time-series encoder trained with JEPA; channel-order equivariant; anomaly detection / classification / forecasting all work with **only a linear probe** on the embeddings; text descriptions act as channel identifiers for cross-dataset generalization. This is nearly the exact shape needed for heterogeneous equipment sensor traces (pressure, RF power, temperature, gas flow as channels)
- **TS-JEPA** (IEEE): predictive control computed *inside embedding space* — control commands derived from predicted future embeddings without reconstructing raw signals; 98.95% communication cost reduction in sensor networks; validates latent-space control as an engineering pattern, not just a vision trick
- HAR-JEPA: VICReg-regularized sensor JEPA; generalizes better on rare/transitional states where supervised models overfit — relevant to rare-fault representation

**INTACT-zero** (see `learned-control-landscape.md`): the manipulation pipeline's arrangement module is JEPA-based — small-model zero-shot sim-to-real evidence already recorded.

## 3. Why this fits LISA structurally

The alignment is not superficial. LISA's needs and JEPA's properties match point by point:

| LISA requirement | JEPA property |
|---|---|
| Small models on customer GPUs (air-gap) | Non-generative latent prediction is far cheaper than generative reconstruction — capacity goes to dynamics, not noise |
| World models for equipment (prediction doc) | JEPA *is* a world-model architecture: predict future embeddings, plan in latent space |
| Rare faults matter more than average behavior | Latent prediction ignores noise but preserves structure — and HAR evidence shows better minority-state generalization than supervised training |
| Heterogeneous multichannel traces (RF, pressure, temp, flow) | CHARM proves channel-aware multivariate JEPA with linear-probe utility — direct template |
| Control at supervisory timescales | V-JEPA 2-AC pattern: action-conditioned latent predictor + MPC over candidate sequences — maps to recipe/parameter adjustment planning exactly |
| Data scarcity | 62 hours of unlabeled video sufficed for zero-shot robot control; equipment traces are similarly unlabeled-abundant, label-scarce |

## 4. The control template, concretely (V-JEPA 2-AC pattern translated to equipment)

```
1. Pretrain encoder on large unlabeled equipment-trace corpora
   (simulation from tracegen first; shadow-mode logs later) — action-free
2. Post-train small action-conditioned latent predictor:
   embedding(state, adjustment action) -> embedding(next state)
   where "action" is recipe/parameter adjustment at R2R timescale
3. Deploy as MPC: at each decision point, roll out candidate adjustments
   through the latent model, score against target outcome embedding
   (e.g. endpoint signature), execute best, repeat closed-loop
4. Solver gate sits OUTSIDE the learned loop: whatever the MPC proposes
   is envelope/constraint-checked before commit — the architecture
   assumption is that the model proposes, verification disposes
```

This is a concrete candidate for the environment-induced architecture track: if latent-space prediction is the right inductive bias for equipment dynamics, then transformers trained on tokenized traces are the wrong baseline, and the comparison must be compute-matched (JEPA-style latent predictor vs autoregressive trace model vs state-space models) on tracegen-generated corpora.

## 5. Open questions for the research track

1. Does latent prediction beat generative reconstruction for *fault-structured* prediction tasks, where the rare structure is small in signal energy? (Noise-ignoring is double-edged: a fault precursor can look like noise.)
2. Collapse regularization interacts with anomaly sensitivity: VICReg variance terms may actively suppress exactly the low-frequency-but-important deviations FDC cares about. Needs a designed experiment, not assumption.
3. MPC-in-latent-space assumes the embedding preserves enough outcome-relevant information for scoring — the scoring function (distance-to-goal embedding) is itself a research object.
4. Sim-to-real gap for equipment traces is narrower than for video (sensor channels are already low-dimensional physical measurements) — possibly the easiest domain in which latent world models could be validated rigorously against held-out physics.

## 6. Build-order interaction

No immediate change: CUDA torch, issue #42, tracegen slice 1 stand. But tracegen design gains one requirement — fixture generation must store raw multichannel traces in a form suitable for self-supervised pretraining (unlabeled corpus), not only labeled fault windows. Cost: nearly zero at generation time; expensive to retrofit. Recorded here so slice 1 implements it.
