# Math and literature map

This document is the project's implementation constitution for mathematical depth, modeled on the operating discipline demonstrated by tangency-labs/fieldcraft: **no implementation without a named mathematical basis and primary literature; no citation without verification**.

## Rules (adopted verbatim in spirit)

1. Every implemented component names the mathematics it implements and the papers/standards it follows, in this file or in the module's own documentation.
2. Citations are verified before inclusion: DOIs resolved, titles/authors checked against Crossref or the publisher. No citation from memory.
3. License hygiene before reading anyone's implementation: MIT/BSD/Apache/ISC/MPL/public-domain code may be read for reference; GPL-family, non-commercial, or license-less code is not opened. Methods are re-implemented from papers, and anything adapted is recorded in attribution.
4. Verification evidence cites the reference value, the tolerance, and the reason for the tolerance — never bare pass/fail where a numeric comparison exists.

## Component → mathematics → literature anchor

| Component | Mathematical basis | Depth required | Literature anchor |
|---|---|---|---|
| Verifier/oracle contracts | type theory, constraint validation semantics (SHACL), certain-answers logic | moderate — read formalism precisely | [ontology-grounded-environments.md](ontology-grounded-environments.md); SHACL spec |
| Numeric tolerance evidence in verifiers | scalar absolute error `abs(observed - reference)` and tolerance-bound conformance decision | low — exact implementation, explicit evidence | verified 2026-12-13: Michaloski, Hedberg, Huang, Kramer (2016), *End-to-End Quality Information Framework (QIF) Technology Survey*, NISTIR 8127, [doi:10.6028/NIST.IR.8127](https://doi.org/10.6028/NIST.IR.8127) — conformance decisions require specification tolerances and measurement uncertainty; Zhao, Kramer, Brown, Hoffman, Hoffman, Rippey, Stone (2012), *Design and Usage Guide for Version 0.92 of the Quality Information Framework Data Model and XML Schemas*, NIST TN 1777, [doi:10.6028/NIST.TN.1777](https://doi.org/10.6028/NIST.TN.1777) — QIF separates definition/nominal/actual/instance aspects; ISO 23952:2020 |
| Frozen numeric regression bands in evidence replay | deterministic fixture comparison; relative-scale band plus a small fraction of absolute tolerance | low — exact implementation | verified 2026-12-13: FieldCraft [verification and validation pattern](https://tangency-labs.github.io/fieldcraft/verification.html) and generated [oracle results](https://tangency-labs.github.io/fieldcraft/oracle.html) — accepted values are frozen, and later drift beyond a narrow fixture band fails even when the reference tolerance still passes; band formula documented there as 10⁻⁹ of the larger value/reference magnitude plus 10⁻³ of absolute tolerance, with a zero-reference absolute-tolerance rule |
| Ontology layer (schema, derivation rules) | first-order logic, Datalog, tuple-generating dependencies, existential rules, the chase, decidability classes | deep reading, moderate application | [ontology-engineering-foundations.md](ontology-engineering-foundations.md) — Mugnier–Thomazo, OBDA survey |
| Source/data integration | schema mappings, ontology-based data access | moderate | Ontop/Graal as reference implementations (section below) |
| pass^k reliability evaluation | binomial reliability, repeated-trial statistics | low — implemented | [agent-posttraining-applied.md](agent-posttraining-applied.md) |
| Post-training loop (SFT/DPO/RLVR) | KL-constrained reward maximization, Bradley–Terry preference model, policy gradient, group-relative advantage, offline execution-validated data curation & worst-state sampling | deep — implementable from scratch | [agent-posttraining-applied.md](agent-posttraining-applied.md); [icml2026-execution-verified-hardware-agents.md](icml2026-execution-verified-hardware-agents.md) (`LLM4Cov` ICML 2026 [arXiv:2602.16953](https://arxiv.org/abs/2602.16953), `Rule2DRC` ICML 2026 [arXiv:2605.15669](https://arxiv.org/abs/2605.15669), `Agentic-IC3` [arXiv:2609.27162](https://arxiv.org/abs/2609.27162)) |
| Virtual process/experiment domain pack (roadmap) | Gaussian processes, Bayesian optimization, acquisition functions, estimation theory (Fisher information, CRLB) | deep | [scientific-industrial-ai-landscape.md](scientific-industrial-ai-landscape.md) |
| Equipment data analysis & supervisory CNC control | multivariate SPC (Hotelling T², PCA/SPE), change-point detection, state-space models, Kalman filtering, EWMA run-to-run control, AAS/OPC UA Method gating, Z3 coupled-envelope verification | moderate-to-deep | SEMI E10/E79/E120/E125 standards; [precision-machining-and-process-lines.md](precision-machining-and-process-lines.md); [cnc-equipment-agent-control-and-ontologies.md](cnc-equipment-agent-control-and-ontologies.md) (verified 2026-12-31: `10.3390/app16115428`, `10.3390/machines14010089`, `10.1038/s41598-026-78651-7`, `arXiv:2610.01364`, `arXiv:2510.15428`) |
| Test-time model steering & world-model verification (research) | latent/weight-space intervention, energy-based / JEPA surprise scoring vs. deterministic SPC baselines | literacy-to-moderate — track primary evidence & limitations | [weight-space-programming.md](weight-space-programming.md); [latent-space-programming.md](latent-space-programming.md); [jepa-and-latent-architectures.md](jepa-and-latent-architectures.md) |
| Simulator/surrogate oracles & test-time recipe optimization (roadmap) | inverse problems, adjoint methods, reverse-model input search (`MFL`), numerical optimization, uncertainty quantification | literacy-to-moderate: judge what simulators compute, implement verified inverse-search baselines | [semiconductor-equipment-ai-evidence.md](semiconductor-equipment-ai-evidence.md) (`STwinner` `10.1016/j.device.2025.101026`, `MFL` [arXiv:2505.16060](https://arxiv.org/abs/2505.16060), `OPC Agent` [arXiv:2408.12775](https://arxiv.org/abs/2408.12775)); FieldCraft as existence proof of verified-solver practice |
| Control/policy learning (roadmap) | MDP/POMDP, constrained MDP, model-based and offline RL, MPC as baseline | moderate — evaluate claims, implement baselines | landscape doc |

## Reference implementations (do not rebuild)

- **Ontop** (Apache-2.0) — ontology-mediated query answering in production form: relational sources exposed as virtual knowledge graphs, SPARQL→SQL rewriting, OWL 2 QL. The integration layer's reference.
- **Graal** (CeCILL, LIRMM graphik-team) — existential-rules toolkit from the theory's home laboratory: chase variants, query rewriting, rule analyser for decidable classes. The schema-CI concept (mechanical decidability checks on added rules) is borrowed from here.
- **pySHACL** — SHACL validation for the oracle layer.
- **XTDB** — bitemporal storage pattern (valid time / transaction time) for evidence and state history.
- **Palantir OSDK/foundry-platform-python** (Apache-2.0 API clients) — the ontology engine itself is closed, but the public API surface documents the action-type contract shape: typed objects, parameterized actions as first-class endpoints, per-ontology generated type-safe clients. That generated-client pattern is directly applicable to domain-pack interfaces.

## What this means for depth honestly

The project does not require inventing mathematics. It requires faithful implementation of published methods with verification against reference values — the FieldCraft standard. Depth is asymmetric by design: deepest in the ontology/logic core (the control plane's own mathematics), implementable in post-training, literate in the continuous mathematics of domain simulators, which domain experts supply.
