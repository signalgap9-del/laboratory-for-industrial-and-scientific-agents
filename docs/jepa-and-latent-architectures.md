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

## 7. Deep dive: CHARM — why this specific paper matters beyond "time-series JEPA exists"

Source: Dutta, Pastrana, Pakazad, Ohlsson — *Giving Sensors a Voice: Multimodal JEPA for Semantic Time-Series Embeddings*, ICML 2026 (PMLR 306:27330-27378). Venue verified: top-tier. Ohlsson's Linköping group is established in system identification/control-adjacent ML — a quality signal for sensor-domain work.

The paper solves, one by one, the exact problems that have blocked foundation models for industrial sensor data:

**1. The channel-identity problem — solved with text.** Industrial time series are heterogeneous: every equipment type has different sensor sets with vendor-specific names, and channels carry meaning a bare number stream does not (RF forward power in watts behaves differently from chamber pressure in mTorr). CHARM feeds each channel a **textual description** as its identifier. The transformer thus receives not anonymous streams but *named physical quantities* — semantic priors about what a quantity is transfer across datasets and equipment types. This is the cross-equipment transfer mechanism this domain has never had.

**2. The variable-channel-set problem — solved with equivariance.** The encoder is **equivariant to channel order**: permute the inputs and the outputs permute consistently. Different tools expose different subsets of sensors in different orders; an equivariant architecture treats channel sets as sets, not fixed vectors. This is the structural requirement for a single model spanning heterogeneous equipment fleets.

**3. The deployment-economics problem — linear probe sufficiency.** Anomaly detection, classification, and short/long-term forecasting all work with *only a linear probe* on the frozen embeddings. That means the embeddings themselves are the asset: pretrain once, deploy per-customer as tiny linear heads — matching air-gapped small-compute deployment exactly. The heavy model never needs retraining per site.

**4. The auditability problem — description-aware gating.** The architecture exposes learned **inter-channel relationships** through its gating — interpretable structure rather than a black box. In equipment these relationships are physically meaningful (RF power couples to plasma density, pressure couples to gas flow). Industrial customers and safety auditors require exactly this class of explanation.

**5. What actually drives performance — the honest ablation.** The paper's own decomposition: gains come **primarily from the JEPA objective and the conditioning architecture**, with text descriptions serving mostly as channel identifiers for cross-dataset generalization. Read precisely: semantic channel naming is a *transfer* mechanism, not an in-distribution performance mechanism. Both matter, but for different reasons — do not conflate them when designing experiments.

**Recorded unknowns** (full PDF not yet analyzed — binary extraction failed, OpenReview bot-gated): benchmark suite composition, model scale, training corpus size, whether any industrial (as opposed to public benchmark) data was used. Before building on CHARM, obtain the PDF and check: (a) whether benchmarks include any high-frequency industrial control traces or only canonical public TS benchmarks; (b) embedding dimension and probe protocol details needed for compute-matched replication.

**Design consequence for LISA — the equipment substrate gains a representation layer.** The LeRobot-shaped hole analysis identified the missing substrate as format+simulator+policies. CHARM reveals the missing piece one level down: a **channel-semantics registry** — standardized textual descriptions for equipment sensor channels (SEMI EDA self-description metadata is the natural home; it already names process variables). If tracegen emits channels with standard physical descriptions from day one, any future CHARM-style encoder can consume them without per-site renaming. Cost at generation time: zero. Cost of retrofitting: renaming the world. This is now a tracegen slice-1 requirement alongside the unlabeled-corpus requirement (section 6).

## 8. The impossibility result — Lean-verified, and exactly the failure mode flagged in section 5

Source: *Why JEPA and LeJEPA Can Fail at Every Global Optimum: A Mathematical Impossibility Result for Predictive Representation Learning*, arXiv 2612.26987 (2026-12-16), with 153 Lean 4 modules verifying the finite counterexamples (github.com/jsmy-CTH/why-jepa-can-fail). Read together with the positive-direction companion literature: LeJEPA/SIGReg (arXiv 2511.08544) and *When Does LeJEPA Learn a World Model?* (arXiv 2605.26379), plus the multi-timescale boundary analysis *When Does LeJEPA Lose Fast Variables?* (Zenodo 25311262).

**The theorem, plainly.** The authors construct a stationary process with two independent coordinates: a slow background A (10,000 values, retained with probability alpha=199/200 per step) and a faster task variable B (100 classes, beta=98/99). The fixed task is to predict the next class. Raw input permits 99% accuracy. Yet **every globally optimal code** for the predictive objectives depends only on A — the slow background — and discards B entirely: 1% accuracy, zero mutual information with the task. This is not the trivial collapse pathology: constant optima are excluded, the objectives attain their minima, and the construction holds at any sufficiently small positive excess loss. The mechanism is structural: predictive loss rewards whatever is most temporally persistent. Slow variables dominate because they are predictable far ahead; fast task variables are inherently less predictable, so the encoder can reach the global optimum while throwing them away. Two further examples cut deeper: **an action-conditioned loss can select a code useless for control** (a direct hit on the V-JEPA 2-AC template in section 4), and an active-supply penalty can transmit only the background at every optimum.

**The boundary, honestly drawn.** This is a designed counterexample, not a death sentence: in Gaussian worlds LeJEPA *provably identifies* the true latents up to rotation (linear identifiability theorem). The truth is conditional: identifiability holds in well-separated multi-timescale Gaussian-ish worlds and fails in adversarial-but-stationary constructions. The artificiality criticism is fair — alpha and beta are tuned close, the background alphabet is huge — but the theorem's value is not its parameter values, it is the *existence proof* that training loss optimality and task-information preservation are logically independent properties. Nobody gets to assume their trained encoder kept the fast variables; it must be measured.

**What this means for equipment, concretely.** Equipment traces are exactly the dangerous shape: slow drift (chamber aging, thermal soak, sensor drift — the backgrounds) dominates predictability, while fault precursors are fast, small-in-energy, and rare — the task. A JEPA-style encoder trained purely on predictive loss has a theorem-backed license to discard fault precursors entirely while posting beautiful training metrics. The defenses, mapped to the theorem's own mechanisms:

1. **Probe measurement is not optional** — per-class linear-probe accuracy on frozen embeddings measures exactly the quantity the theorem says can vanish. This was already the evaluation plan; it is now understood as the detector for a proven failure mode, and it must be reported per fault class, not in aggregate — aggregate accuracy hides discarded rare classes behind majority-class performance.
2. **Fixed future targets prevent state merging** — the paper itself gives this condition; prediction horizon design is a defense parameter, not a convenience choice.
3. **Multi-scale prediction horizons** — forcing prediction at fast timescales raises the cost of discarding fast variables; the multi-timescale boundary analysis quantifies where fast variables survive.
4. **Action-conditioning is not automatically safe** — the control-useless-code example means the section-4 MPC template requires the same probe discipline on the action-conditioned predictor, and the solver gate outside the loop is non-negotiable: the theorem is precisely about optimization succeeding while utility collapses, which is what external verification exists to catch.
5. **Shadow-mode validation catches what training cannot** — per-class detection performance on real shadow data is the deployment-level detector. The validation cascade was designed for model errors; it equally catches representation-level information loss.

**The research-program upgrade.** Open questions 1–2 of section 5 are no longer speculative — they are a theorem-backed experimental program, and tracegen is the ideal instrument: construct equipment-like traces with controlled timescale separation (slow drift vs fast precursors at tunable ratios), train JEPA-style encoders, and map the exact boundary where fast variables survive as a function of horizon design, regularization, and target construction. This is a compute-cheap, oracle-native experiment that foundation-model groups cannot run because they lack controlled physical ground truth — and it converts a scary impossibility result into a measurable design space. Recorded as a candidate experiment for the architecture track, priority just below the compute-matched baseline comparison.

## 9. INTACT (zju3dv/INTACT-JEPA) — the inverse question, and the empirical response to the discard problem

Source verified 2026-12-25: github.com/zju3dv/INTACT-JEPA (MIT license, ~1.6k stars, actively maintained), arXiv 2607.26056, Zhejiang University State Key Lab of CAD&CG + Tsinghua AIR + RoboParty Lab. Checkpoints on HuggingFace (INTACT-JEPA/INTACT). Same lineage as INTACT-zero (section on learned-control landscape): this is the research program behind the 18M zero-shot sim-to-real demos.

**The core insight — the inverse question.** Forward world models answer "what happens if I execute this action?" but deployment asks the inverse: "which action realizes this intent?" The V-JEPA 2-AC pattern (section 4) answers the inverse question by *searching* — CEM/MPPI roll out many candidates through the forward model at every step. INTACT instead **learns the intent-to-action correspondence end to end**: one conditional operator maps observed change and goal intent directly to an action law. Result: zero-search control at 3.9–4.8 ms latency, 95.61% Direct macro success on their benchmark suite, trained in 1 epoch. This is a genuinely different control architecture from MPC-in-latent-space — and a candidate resolution of the tension in section 4's template.

**Why it matters against the impossibility result (section 8).** The discard theorem hits prediction-only objectives: task information can vanish because nothing in the loss depends on it. INTACT's end-to-end design makes action performance part of the gradient path — end-to-end action gradients retain action-effective information while suppressing nuisance, in their framing. A representation that discarded control-relevant fast variables would directly degrade the training loss, which is precisely the structural defense the theorem implies. Note the live adversarial conversation: the impossibility paper (December) explicitly analyzes mechanisms in LeWorldModel and SADL — this lineage — while INTACT's own updates recommend SADL to prevent representation collapse in multitask training. This is what a research front looks like: theorems and architectures co-evolving in months, not years.

**Reproduction facts.** Locked environment: Ubuntu 22.04, Python 3.10, PyTorch 2.6.0, CUDA 12.4. Datasets are the public LeWM simulation benchmarks (PushT, ogbench cube, reacher, tworoom) — **no robot hardware required; evaluation is in simulation**. Smoke tests run on one GPU in one optimizer step; multitask smoke uses four. Full training is measured in epochs, not weeks. This is reproducible on a single rented cloud GPU — rare for world-model research.

**Recorded caveats.** Benchmarks are manipulation sims, not equipment; 95.61% is in-distribution sim evaluation; the zero-search controller's robustness under distribution shift is exactly what the discard theorem warns must be *measured* rather than assumed. Read the paper's evaluation protocol before citing numbers anywhere.
