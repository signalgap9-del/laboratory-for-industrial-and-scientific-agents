# Roadmap

This roadmap describes credible engineering direction, not promised delivery dates. The core boundary remains patch generation plus offline validation.

## v0.1 — local working slice (current)

- Deterministic offline mock provider.
- Eight-fixture infrastructure repair suite.
- Independent structural and fixture-specific verifiers.
- Unified-diff safety and application.
- Evidence bundle, Markdown report, replay.
- Maintainer-grade repository scaffolding.

## v0.2 — contract hardening

- JSON Schema or generated reference schema for `task.yaml` and `evidence.json`.
- Compatibility tests with golden evidence bundles.
- More precise unified-diff coverage, including creation/deletion edge cases and CRLF policy tests.
- Suite manifest with explicit task ordering and pack metadata.
- Richer repair feedback serialization instead of plain message strings.
- Canonical public maintainer/contact metadata and real project URLs.

## v0.3 — stronger infrastructure oracles

- Optional read-only `tofu fmt -check` / `tofu validate` adapter when explicitly installed.
- Optional Kubernetes schema validation adapter without cluster access.
- Dockerfile parser improvements for heredocs, build stages, and lint rule configurability.
- GitHub Actions schema-aware validation without executing workflows.
- Clear separation between automatic format invariants and pack-specific policy.

## v0.4 — execution isolation

- Provider process isolation with resource limits.
- Optional containerized runner profile.
- Filesystem allow/deny policy enforced outside the provider process.
- Network-disabled test harness enforcement rather than convention-only offline operation.

## v0.5 — provider and model interoperability

- Keep the deterministic offline provider as the regression floor.
- Harden the OpenAI-compatible adapter against a real local endpoint before claiming support.
- Add tested examples for at least one local serving path (for example vLLM, SGLang, or Ollama) rather than listing logos.
- Evaluate Hugging Face model/artifact distribution only after the evidence format is stable.
- Treat Tinker-style post-training experiments as evaluation-controlled adapters: compare adapters/checkpoints by verified task outcomes, cost, latency, and failure modes rather than vibes.

## v0.6 — solver pack ecosystem

- Authoring validation command (`practicum pack check`).
- Fixture corpus metadata, license tracking, and mutation/fault taxonomy.
- Additional applied repair/evaluation packs only where independent offline oracles are meaningful.
- Regression comparison across evidence bundles without turning fixture pass counts into misleading benchmark claims.

## Platform and ecosystem compatibility track

The platform operates inside the standard software ecosystem rather than beside it. Items are tracked as GitHub issues; they land through the issue+PR workflow in CONTRIBUTING.md.

- **#12 — portable artifact storage.** Evidence bundles, verifier-filtered datasets, and checkpoints behind an S3-compatible abstraction: local filesystem as the offline default, SeaweedFS/MinIO for local S3 semantics, AWS S3 and GCS interoperability API in deployment. No provider lock-in; air-gapped on-premise stays a first-class target.
- **#13 — Blackwell verification.** Training-loop slice executed on actual Blackwell hardware with date-stamped version pins (CUDA 12.8+, sm_120 wheels, vLLM/SGLang). Compatibility claims are live-verified, never recalled.
- **#14 — Hugging Face integration.** Pull open-weight models/datasets with pinned revisions; publish verifier-filtered datasets as Hub datasets carrying evidence metadata.
- **#15 — OCI container image.** Runs identically on AWS ECS/EKS, GCP Cloud Run/GKE, Kubernetes generally, and local docker. Kubernetes deployment manifests follow the image.
- **#16 — supply-chain hardening.** Dependabot, dependency review, pip-audit, SHA-pinned actions delivered in PR #21; signed releases and SBOM at first release cut.
- **#17 — license detection.** GitHub reads LICENSE correctly as Apache-2.0 for enterprise legal tooling.
- **#18 — experimentation substrate.** Domain-pack oracles wrapping real engineering/scientific tooling — SolidCraft/CADCraft-class CAD kernels, FieldCraft-class CAE, scientific simulators — so solver experiments produce machine-checkable verdicts.

## Domain-pack research directions

These are directions for specialized-agent packs, not current coverage:

- **Infrastructure and platform operations** — stronger Kubernetes/Tofu/Docker/CI oracles, then controlled incident scenarios.
- **Defensive cybersecurity** — vulnerability localization and patch validation in owned fixtures, differential pre/post-patch evidence, fuzzing infrastructure; no operational exploitation content.
- **Financial-market simulation** — falsification-first research environments using market simulators and execution/backtest infrastructure; no autonomous-profit or market-manipulation claims.
- **Biomedical and scientific workflows** — virtual process optimization, budgeted experiment selection, structure/property prediction pipelines, laboratory protocol simulation, imaging/model validation, and explicit wet-lab/clinical validation boundaries.
- **Chip design and hardware verification** — OpenROAD/cocotb-style RTL-to-GDS and hardware-testbench oracles, plus later FPGA/accelerator-infrastructure measurements where relevant.
- **Inference-system operation** — serving configuration repair, throughput/latency/cost measurement, and cost per verified successful task across local/open-weight models.

## Later research directions

- Cost/latency accounting adapters using provider-reported usage and explicit pricing tables.
- Evidence signing and transparency metadata.
- Redaction pipelines for sensitive configuration text.
- Human review workflow around patches and evidence.
- Thin MCP/IDE/Hugging Face adapters over stable CLI/API/schema contracts.

## Explicit non-goals

- Autonomous production mutation.
- "AI fixed your cloud" marketing claims.
- Benchmark numbers without independently meaningful tasks and methodology.
- A general replacement for Terraform/OpenTofu, Kubernetes, CI, or cloud-native validation tools.

## Research-informed implementation inventory (2026-12)

Sequenced build items derived from the verified evidence base (`docs/semiconductor-equipment-ai-evidence.md`, `docs/math-and-literature-map.md`). Rule: literature citations land in the map before implementation starts.

**P0 - verification depth (upgrades existing code)**
- [x] numeric tolerance + reference + reason-per-tolerance in verifiers, replacing boolean-only verdicts where numeric comparison exists
- [x] frozen regression bands on evidence re-verification
- [x] generated verification-evidence document (oracle page) from test/fixture results

**P1 - ontology first slice**
- object/link type schema over current fixture objects, SHACL shapes as constraints
- pySHACL validation integrated as a verifier - the first ontology-grounded oracle
- provenance fields (source, confidence, valid-time) in the evidence schema, per QIF/defense-derived requirements

**P2 - action layer (not available open-source anywhere)**
- action-type specification: parameterized actions with SHACL pre/postconditions
- domain-pack schema to typed solver interface generator (the Palantir OSDK pattern)

**P3 - integration and post-training bridge**
- Ontop pilot mapping a SQL fixture as a virtual knowledge graph
- trajectory schema: action executions to (state, action, verdict) triples as post-training datasets

**Domain-pack candidates in evidence order**
1. wet-process virtual optimization - strongest evidence base (DOE factor structure, PRE/damage/etch multi-objective physics, regime-encoded recipes)
2. chamber-matching task family - once virtual process infrastructure exists
3. SECS/GEM equipment simulator as in-house oracle substrate - license-clean by construction

