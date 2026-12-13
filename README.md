# LISA — Laboratory for Industrial and Scientific Agents

![One verification layer, many sciences: biology, materials science, optics, semiconductors, finance, infrastructure around a verification control plane](docs/media/hero.svg)

**Bring an open-weight model. Post-train it into an industrial or scientific agent whose work is machine-checked.** Independent oracles — never the solver — decide correctness. Verified outcomes feed the post-training loop, so the machinery that grades the agent also manufactures its training data.

[Documentation](#documentation-map) · [Oracle evidence](docs/oracle.md) · [Roadmap](ROADMAP.md) · [Literature map](docs/math-and-literature-map.md) · Apache-2.0

**Status: alpha — working end to end offline.** First executable wedge: infrastructure-configuration repair. Next: SHACL shapes as first-class verifiers — the operational-ontology wedge into the scientific domains.

## The loop

```
open-weight model → agent attempts real tasks → independent oracle verifies
        ↑                                                     |
        └── SFT/QLoRA/DPO ← verifier-filtered datasets ← evidence bundles
```

Every run produces replayable evidence. Every dataset row is oracle-filtered. Every promotion is gated on pass^k regression. This is the full post-training stack — deep learning, RLVR, evaluation — built around verification rather than bolted onto it.

**Why this exists:** Palantir's published AutoResearch system runs this loop inside Foundry — ontology-structured workflow episodes become training mixtures, recipes are searched, models are promoted through evaluation gates, and every experiment lands back in the ontology as the institution's owned asset. It is the right architecture, and it is closed. LISA implements the same loop as an open control plane: episodes are evidence bundles, mixtures are verifier-filtered datasets, recipes are training configurations with lineage, promotion is pass^k-gated, and the institution's assets are files it owns — no platform required. The correspondence is structural, not marketing: read the loop above against the AutoResearch workflow and the mapping is one-to-one.

> **Boundary:** patch generation and offline validation only. LISA does not mutate production systems, apply cloud changes, contact a cluster, or execute generated shell commands.

## Quickstart

```bash
python -m pip install -e .[test]   # Python 3.11+, no API keys needed offline
python -m pytest                   # regression floor
lisa demo                          # one fixture end to end
lisa run --suite fixtures/infra-config   # full suite, evidence in .lisa/
lisa replay .lisa/<bundle>         # provider-free, network-free verification replay
lisa sync --bundle .lisa/<bundle> --store s3://bucket/prefix   # replicate evidence to object storage
```

**AI agents:** this repo ships `llms.txt` and a pure-stdlib MCP server — one line and verification becomes a native tool inside your harness:

```bash
claude mcp add lisa -- python -m lisa.mcp    # Claude Code
codex mcp add lisa -- python -m lisa.mcp     # Codex
```

## Bring a model, train it here

Open-weight candidates for solver experiments and post-training — verified live, never recalled from memory. Date-stamped December 2026 ([Artificial Analysis](https://artificialanalysis.ai/models/open-source)):

| Model | Intelligence Index | Scale | Role in the loop |
|---|---|---|---|
| Kimi K3.1 Pro | 47 | 2.8T / 104B active | Frontier solver — rented/cloud GPUs |
| Amazon Ergo | 38 | 1.1T / 55B active | Large-scale solver experiments |
| DeepSeek V4.1 Flash | 32 | 552B / 16B active | Cost-efficient solver fleet |
| Inkling 2 Small | 31 | 594B / 17B active | Solver + post-training candidate |
| Inkling 2 Mini, Qwen4 35B-class, Gemma 4-class | — | consumer-scale | **Post-training substrate** — SFT/QLoRA/DPO on consumer or single-pod GPUs |

## Composition matrix

LISA is one control plane in a real ecosystem — these are the concrete systems it composes with, and the exact integration mechanism. An integration is claimed only where it has been exercised end to end.

| Layer | System | Mechanism | State |
|---|---|---|---|
| **Agent harnesses** | Claude Code | Managed provider adapter + MCP server (verification as a native tool) | **Shipped** |
| | Codex CLI | Managed provider adapter + MCP server | **Shipped** |
| | [prime-agent](https://github.com/PrimeIntellect-ai/prime-agent) | Harness aligned with verifiers/prime-rl; composes through the external-provider contract — evidence envelopes are the interop layer | Contract-verified |
| | deepagents, OpenHands SDK | External-provider contract: any process emitting unified diffs | Contract-verified |
| **Eval/training frameworks** | [Harbor](https://github.com/laude-institute/harbor) | Task fixtures map onto Harbor-style eval structure; evidence bundles carry what eval frameworks cannot grade | Contract-compatible |
| | [verifiers](https://github.com/primeintellect-ai/verifiers) + Environments Hub (Prime Intellect) | LISA domain wedges package as verifiers-format environments — industrial/scientific oracles the hub does not have | Tracked — interop design |
| | TRL / PEFT | The post-training spine's actual training libraries (SFT/QLoRA/DPO) | Implemented, mock-backed |
| **Serving** | vLLM, SGLang | OpenAI-compatible endpoints — `--provider openai-compatible` | Exercised on RunPod |
| | [PolyStrata](https://github.com/simplexai-labs/PolyStrata) | One-click consumer-GPU serving | Documented path |
| **Model/data hub** | Hugging Face | `lisa.hub` — pinned-revision pulls, dataset publish with verification-provenance cards | **Shipped** |
| **Object storage** | AWS S3, GCS (S3-interop), SeaweedFS, MinIO | `lisa sync` + `lisa.storage` — one interface, local FS default | **Shipped** (live-service verification pending) |
| **Orchestration** | Temporal-class durable execution | Candidate substrate for multi-hour training/eval loops | Tracked |
| **Experiment substrates** | build123d/OpenCASCADE | `lisa.cad` geometric oracle — real kernel, not mocks | **Shipped** |
| | SolidCraft/CADCraft/FieldCraft-class CAE, qiskit | Oracle-wrapped as domain packs so experiments produce evidence | Design — [#18](https://github.com/signalgap9-del/laboratory-for-industrial-and-scientific-agents/issues/18) |
| **Ontology toolchain** | SHACL engines (pySHACL), RDF/OWL tooling | Operational ontologies as executable verifiers — typed objects/actions | Active research |

## Where it runs

| Environment | What runs there | Notes |
|---|---|---|
| Local machine | Full control plane, offline mock, replay, tests | Pure Python + PyYAML; no network, no keys |
| Consumer GPU | Solver experiments via PolyStrata or vLLM localhost endpoint | Zero cost per run |
| AWS / GCP / on-prem object storage | S3-compatible artifact storage — one interface, local FS default | SeaweedFS/MinIO for air-gapped |
| RunPod-class GPU rental | Post-training loop — see `runpod/RUNBOOK.md` | Executable runbook, copy-pasteable |
| Blackwell GPUs | Verification tracked in [#13](https://github.com/signalgap9-del/laboratory-for-industrial-and-scientific-agents/issues/13) | sm_120/CUDA 12.8+ — verified live, not assumed |
| Air-gapped on-premise | First-class target — offline-first is the architecture, not a feature | Customer NVIDIA GPUs |

## How it works

![The control plane: the solver proposes, the independent oracle decides, evidence replays without a provider, and verified outcomes re-enter as post-training signal](docs/media/control-plane.svg)

![Real captured output: offline demo, suite run, oracle generation, and provider-free replay](docs/media/terminal-demo.svg)

*Real output from the offline fixture suite — a harness regression floor, not a model benchmark. Every figure is regenerated by `python tools/render_readme_figures.py`.*

## Research areas

| Area | Question | State | Evidence |
|---|---|---|---|
| **Verification depth** | What makes an oracle independent enough that its verdicts can train the solver? | Shipped | [verifier-contract](docs/verifier-contract.md) · [oracle](docs/oracle.md) |
| **Post-training spine** | Evidence → verifier-filtered datasets → SFT/QLoRA/DPO → pass^k promotion gates — the open counterpart of the AutoResearch loop | Implemented, mock-backed | [training-loop](docs/training-loop-architecture.md) · `runpod/` |
| **Operational ontologies** | Can typed objects/actions + SHACL shapes serve as executable verifiers for industrial software? — the open counterpart of the Fine-Tuning Ontology | Active research | [ontology-grounded-env](docs/ontology-grounded-environments.md) · [foundations](docs/ontology-engineering-foundations.md) |
| **Physical AI / belief-state estimation** | How do oracle-verified evidence and POMDP-style belief updating compose? | Research direction | [research-backlog](docs/research-backlog.md) |
| **Autonomous agents** | Proactive always-on agents (Reflexion lineage): which autonomy classes admit verification before execution, and does reflexive memory train better than it prompts? | Research direction | [curation set](docs/autonomous-agents-curation.md) |
| **Scientific domain wedges** | Which consequential domains admit offline oracles strong enough to follow infrastructure? | Direction | [landscape](docs/scientific-industrial-ai-landscape.md) |

LISA does not rebuild what exists — gym-class RL environments, physics simulators, training frameworks, and harnesses are composed as substrates. What they lack is what LISA adds: independent oracles, executable evidence, and the data-manufacturing loop for consequential industrial and scientific domains.

### Domain wedges

| Domain | Oracle substrate | State |
|---|---|---|
| Infrastructure configuration | Structural + fixture-specific verifiers (GHA, Dockerfile, Kubernetes, OpenTofu) | **Shipped** — 8-fixture suite |
| Manufacturing design (CAD) | `lisa.cad` — geometric verification on a real OpenCASCADE kernel: interference, coaxiality, clearance, face-mate, dimension, insertion | **Shipped** |
| Semiconductor process/equipment | SEMI standards map, APC/FDC evidence base, virtual metrology — the operational layer, adjacent to where computational-lithography and metrology-control research (ASML/TU Delft-lineage surrogate models, anomaly detection) meets production | Research — [standards](docs/semiconductor-equipment-standards.md) · [evidence](docs/semiconductor-equipment-ai-evidence.md) |
| Optics / computational lithography, materials inverse design, biology/biomanufacturing control, finance/market simulation | Simulator and analyzer substrates per literature | Direction — evidence first in `docs/` |

## Research program

![Research program lanes: verification depth (shipped), post-training spine (implemented, mock-backed), operational ontologies (active research), domain expansion (direction)](docs/media/research-program.svg)

Every implemented mechanism names its mathematics and primary literature in [docs/math-and-literature-map.md](docs/math-and-literature-map.md) — licenses audited before opening anyone's code — and every numeric claim ships with a reference value, a tolerance, and a reason for the tolerance.

## Integration workflow

![Integration tree: solvers, models, oracles, and the post-training loop composing around the control plane](docs/media/ecosystem-tree.svg)

1. **Install** — `pip install -e .`
2. **Pick the solver path** — managed adapter (`claude-code`/`codex`/`external`), MCP tools, manual JSON loop, or your own harness
3. **Optional local model** — PolyStrata one-click install → `--provider openai-compatible --openai-base-url <localhost-endpoint>`
4. **Run and replay** — `lisa run`, `lisa replay`, `lisa oracle`
5. **Replicate and publish** — `lisa sync` to object storage; `lisa.hub` pushes datasets with evidence-provenance cards
6. **Scale out** — vLLM/SGLang serving; NeMo Fabric/Helix/Relay converge on the same environment–oracle–evidence separation

## Documentation map

| Document | Contents |
|---|---|
| [docs/c4-architecture.md](docs/c4-architecture.md) | Visual architecture: system context, container, component views |
| [docs/training-loop-architecture.md](docs/training-loop-architecture.md) | Evidence → datasets → training → pass^k promotion |
| [docs/agent-posttraining-applied.md](docs/agent-posttraining-applied.md) | Verification-filtered SFT, correction-pair DPO, RLVR mechanics |
| [docs/autonomous-agents-curation.md](docs/autonomous-agents-curation.md) | Reflexion-lineage curation, harness substrates, R5 research charter |
| [docs/industrial-ontology-agent-design.md](docs/industrial-ontology-agent-design.md) | Ontology-as-typed-tools design base, Palantir patent primary sources, ASML-lineage ML literature, CAD/PLM object/link/action mapping |
| [docs/ontology-grounded-environments.md](docs/ontology-grounded-environments.md) | NIST OntoSTEP/QIF, SHACL-as-oracle, Palantir action-type pattern |
| [docs/ontology-engineering-foundations.md](docs/ontology-engineering-foundations.md) | Existential rules, OMQA, provenance/uncertainty modeling |
| [docs/scientific-industrial-ai-landscape.md](docs/scientific-industrial-ai-landscape.md) | Primary-source landscape across the scientific domains |
| [docs/semiconductor-equipment-standards.md](docs/semiconductor-equipment-standards.md) | SEMI SECS/GEM + EDA E120/E125/E164 standards map |
| [docs/semiconductor-equipment-ai-evidence.md](docs/semiconductor-equipment-ai-evidence.md) | Production evidence: APC/FDC, chamber matching, virtual metrology |
| [docs/research-backlog.md](docs/research-backlog.md) | Active research charter (R1–R4) |
| [docs/cross-agent-compatibility.md](docs/cross-agent-compatibility.md) | Exact external-agent contract and acceptance checklist |
| [docs/security-model.md](docs/security-model.md) | Trust boundaries and isolation semantics |
| [docs/math-and-literature-map.md](docs/math-and-literature-map.md) | Implementation constitution — every component names its literature |
| [docs/oracle.md](docs/oracle.md) | Generated oracle evidence with references/tolerances/regression bands |
| [ROADMAP.md](ROADMAP.md) | Milestones + platform/ecosystem compatibility track |
| [src/lisa/mcp/install.md](src/lisa/mcp/install.md) | MCP install for Claude Code, Codex, generic clients |

## Maintainer and contact

Built and maintained by **Yunseop Im** — applied AI engineer. Evaluating this work or want to use it: [linkedin.com/in/yunseop-im-207a7215a](https://www.linkedin.com/in/yunseop-im-207a7215a/) · [tristayunsub@gmail.com](mailto:tristayunsub@gmail.com).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) — issues and PRs, proposal tiering for contract changes, verification evidence as the merge bar. Apache-2.0. `SECURITY.md` for vulnerability reporting.
