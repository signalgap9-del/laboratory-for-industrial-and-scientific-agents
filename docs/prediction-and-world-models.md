# Prediction and World Models — the "seeing the future" research line

Status: research reference, v1. Date: 2026-12-24. Companion to `frontier-recipes-and-prior-art.md`.
Framing: "a model that sees the future" is not one technology. It decomposes into distinct technical objects with different oracle structures — and one of them is already load-bearing inside LISA.

## 1. What "seeing the future" decomposes into

| Object | What it predicts | Oracle for training/verification | Domain examples |
|---|---|---|---|
| Time-series forecaster | future values of observed signals | the future itself — rolling-origin evaluation is free and unforgiving | equipment sensor drift, predictive maintenance, RUL estimation |
| World model | next state given (state, action) — the environment's transition function | physics residuals, held-out trajectories, downstream task success | chamber state evolution, robot dynamics, molecular dynamics |
| Surrogate/neural operator | the input-output map of an expensive simulator | solver agreement on held-out parameters | plasma simulation, CFD, electromagnetic field solves |
| Outcome predictor | the result of a process before running it | experimental outcomes (expensive, slow — the scarce one) | film quality from recipe, drug activity, yield |

The fourth row is where the money is and where the oracle is scarcest: outcomes cost real experiments. This is why the first three matter strategically — they are trainable with cheap oracles, and they compose into the machinery that attacks the fourth.

## 2. The load-bearing insight: a world model is both product and infrastructure

A verified world model does double duty, and this is the architectural reason prediction belongs inside this lab rather than as a separate interest:

1. **As product**: predictive maintenance and RUL estimation over equipment sensor traces are literally future-seeing as a sellable capability — this is the equipment-operations domain vocabulary itself.
2. **As RL infrastructure**: a world model accurate enough to trust becomes the environment for model-based rollouts. Real equipment cannot be queried millions of times; a verified surrogate can. The Dreamer line of research (Hafner et al.) established that policies can be trained entirely inside learned models. The catch that decides everything: model exploitation. A policy trained in a learned model will find the model's errors unless the model is held to verification standards — which connects world-model quality directly to the oracle discipline that is this repo's core competency.

Prediction quality is therefore not a side metric: it is the gate that determines whether cheap rollouts are real evidence or self-deception. A world model without a verification harness is a hallucination machine that trains other hallucinations.

## 3. Literature anchors (dated, primary — implement per verified-literature rule)

- Ha and Schmidhuber, "World Models" (2018) — the conceptual frame: agents can train inside their own learned dreams.
- Hafner et al., Dreamer series (2019-2023, DreamerV3) — model-based RL at generality; the master warning about model exploitation lives here.
- Schrittwieser et al., MuZero (2020) — planning with a learned model without knowing rules; relevant to domains where transition rules are partially unknown.
- LeCun's JEPA line (2022-) — prediction in representation space rather than pixel/signal space; the bet that generative reconstruction is the wrong objective. Directly relevant to trace modeling: predict latent fault evolution, not raw waveforms.
- Neural operators: Li et al., Fourier Neural Operator (2020) — surrogate simulation with resolution-invariant maps; the engineering surrogate line.
- Time-series foundation models (2024-2026 wave: TimesFM, Chronos, Moirai et al.) — pretrained forecasters as baselines; domain fine-tuning of these is the fast path for sensor forecasting, but their zero-shot industrial-equipment performance is unproven and itself a measurable research question.

## 4. Where this intersects the existing build

- `src/lisa/world_model` already implements latent dynamics with an RK4 physics oracle — the seed of exactly this line. It predates this document; the document exists to say what it is for.
- The semiconductor trace generator (issue #39) is the data engine for both roles: training forecasters/world models on synthetic-but-physics-documented traces, and — critically — **verifying** them. A world model of equipment must pass held-out fault-evolution prediction before any policy is allowed to train inside it. That gate is the difference between model-based RL and amplified error.
- Bio is noted but not a near-term domain: molecular outcome prediction has brutal oracle scarcity (wet-lab cost) and crowded incumbents. Equipment operations remains the domain where oracle construction is structurally cheapest.

## 5. Research questions this line generates

1. How much model error can a policy tolerate before learned behavior ceases to transfer? (measurable: train in surrogates of controlled fidelity, evaluate against the RK4 oracle)
2. Do time-series foundation models transfer zero-shot to equipment-trace regimes, or is domain fine-tuning mandatory? (cheap, immediate, publishable either way)
3. Can prediction in latent space (JEPA-style) outperform autoregressive trace reconstruction for fault-evolution forecasting, per unit of compute?
4. The recursive question: does a world model improve faster when its training curriculum is generated by the policy's own failure modes — closing the loop back into the autonomy ladder.

## 6. Eating semiconductor engineering: the layer-by-layer oracle-cost roadmap

The ambition is not equipment-traces-only. The full semiconductor engineering stack is edible — but only in oracle-cost order, because each layer's world model becomes the next layer's environment. The expansion map:

| Layer | Oracle cost | Mechanism | Status |
|---|---|---|---|
| Equipment operations | Cheap — fault injection, operating envelopes, interlock logic | inverse-construction traces (issue #39) | current position |
| Process-chamber physics | Moderate — plasma/RF/surface-reaction simulation literature is mature | physics simulators + documented fault signatures | next expansion |
| Process outcomes (film properties) | Moderate-to-high — **TCAD is the key unlock**: process/device simulation (Sentaurus-class) is industrially trusted, which puts outcome prediction inside oracle-by-simulation range | simulator surrogates verified against solver references | research direction |
| Yield/inline fab data | Wall — data is fab-locked, inaccessible without industry position | none at present | out of reach |

Two structural rules:

1. **Oracle-cost order is the only correct eating order.** Each layer's world model, once verified, becomes the training environment for the next layer — equipment models feed process-physics RL; process surrogates feed yield reasoning. Eating in order makes each successive layer cheaper; jumping layers means paying for oracles with real experiments, which is unaffordable.
2. **The endgame has a name: the integrated process-outcome world model is what the equipment industry calls a digital twin.** Incumbents (Lam, TEL class) pursue it with proprietary data at massive cost. The oracle-by-construction path — physics-documented simulation plus verification discipline — is the only route open without fab data access, and it converges on the same prize from the opposite direction.

Honesty note: TCAD-class simulators are commercial and license-bound. The near-term path uses published process-physics literature and open simulation tooling; any commercial simulator integration is a licensing decision deferred until the equipment layer pays for itself.
