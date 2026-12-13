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

> **Boundary:** patch generation and offline validation only. LISA does not mutate production systems, apply cloud changes, contact a cluster, or execute generated shell commands.

## Quickstart

```bash
python -m pip install -e .[test]   # Python 3.11+, no API keys needed offline
python -m pytest                   # regression floor
lisa demo                          # one fixture end to end
lisa run --suite fixtures/infra-config   # full suite, evidence in .lisa/
lisa replay .lisa/<bundle>         # provider-free, network-free verification replay
```

**AI agents:** this repo ships `llms.txt` and an MCP server — point Claude Code or Codex at it and the verify/run/inspect tools attach directly. See [integration](#compose-with-the-agent-ecosystem).

## Bring a model, train it here

Open-weight candidates for solver experiments and post-training — verified live, never recalled from memory. Date-stamped December 2026 ([Artificial Analysis](https://artificialanalysis.ai/models/open-source)):

| Model | Intelligence Index | Scale | Role in the loop |
|---|---|---|---|
| Kimi K3.1 Pro | 47 | 2.8T / 104B active | Frontier solver — rented/cloud GPUs |
| Amazon Ergo | 38 | 1.1T / 55B active | Large-scale solver experiments |
| DeepSeek V4.1 Flash | 32 | 552B / 16B active | Cost-efficient solver fleet |
| Inkling 2 Small | 31 | 594B / 17B active | Solver + post-training candidate |
| Inkling 2 Mini, Qwen4 35B-class, Gemma 4-class | — | consumer-scale | **Post-training substrate** — SFT/QLoRA/DPO on consumer or single-pod GPUs |

Pull any of them from Hugging Face, serve on vLLM/SGLang/PolyStrata, point the solver at the endpoint, and the loop manufactures your training data.

## Where it runs

| Environment | What runs there | Notes |
|---|---|---|
| Local machine | Full control plane, offline mock, replay, tests | Pure Python + PyYAML; no network, no keys |
| Consumer GPU | Solver experiments via [PolyStrata](https://github.com/simplexai-labs/PolyStrata) or vLLM localhost endpoint | `--provider openai-compatible`; zero cost per run |
| AWS / GCP / on-prem object storage | S3-compatible artifact storage — one interface, local FS default | SeaweedFS/MinIO for air-gapped; same API everywhere |
| RunPod-class GPU rental | Post-training loop — see `runpod/RUNBOOK.md` | Executable runbook, copy-pasteable |
| Blackwell GPUs | Verification tracked in [#13](https://github.com/signalgap9-del/laboratory-for-industrial-and-scientific-agents/issues/13) | sm_120/CUDA 12.8+ — verified live, not assumed |
| Air-gapped on-premise | First-class target — offline-first is the architecture, not a feature | Customer NVIDIA GPUs |

## Compose with the agent ecosystem

The solver proposes; the oracle disposes. Anything that can propose a patch can be a solver — including harnesses you build yourself.

| Layer | Bring your own | How it connects |
|---|---|---|
| **Agent runtimes** | Claude Code, Codex CLI, OpenHands SDK, deepagents-style runtimes, [Harbor](https://github.com/laude-institute/harbor)-class eval frameworks | Managed adapters (`--provider claude-code\|codex\|external`), the MCP server, or the manual `inspect → edit → verify` JSON loop — same contract |
| **Custom harnesses** | Multi-agent orchestration you build — science harnesses, domain solvers | Any process emitting unified diffs against the workspace; your harness then also attaches to Claude Code/Codex as a tool |
| **Models** | Any open-weight model — frontier MoE down to consumer scale | OpenAI-compatible serving; Hugging Face pull/publish with evidence-carrying dataset cards |
| **Oracles** | Real tools: test suites, simulators, static analyzers, CAD kernels, SHACL engines | Domain packs wrap ground-truth tooling — models never grade themselves |
| **Evidence** | JSON schemas, exit codes, hash-pinned replayable bundles | The interoperability layer — MCP servers, dashboards, HF datasets are thin adapters over it |

Integrations here are contract-first: an integration is claimed only where it has been exercised end to end.

## How it works

![The control plane: the solver proposes, the independent oracle decides, evidence replays without a provider, and verified outcomes re-enter as post-training signal](docs/media/control-plane.svg)

![Real captured output: offline demo, suite run, oracle generation, and provider-free replay](docs/media/terminal-demo.svg)

*Real output from the offline fixture suite — a harness regression floor, not a model benchmark. Every figure is regenerated by `python tools/render_readme_figures.py`.*

## Research areas

| Area | Question | State | Evidence |
|---|---|---|---|
| **Verification depth** | What makes an oracle independent enough that its verdicts can train the solver? | Shipped | [verifier-contract](docs/verifier-contract.md) · [oracle](docs/oracle.md) |
| **Post-training spine** | Evidence → verifier-filtered datasets → SFT/QLoRA/DPO → pass^k promotion gates | Implemented, mock-backed | [training-loop](docs/training-loop-architecture.md) · `runpod/` |
| **Operational ontologies** | Can typed objects/actions + SHACL shapes serve as executable verifiers for industrial software? | Active research | [ontology-grounded-env](docs/ontology-grounded-environments.md) · [foundations](docs/ontology-engineering-foundations.md) |
| **Physical AI / belief-state estimation** | Agents acting under partial observability need belief models (POMDP-style prediction–correction over world models) — how do oracle-verified evidence and belief updating compose? | Research direction | [research-backlog](docs/research-backlog.md) |
| **Scientific domain wedges** | Which consequential domains admit offline oracles strong enough to follow infrastructure? | Direction | [landscape](docs/scientific-industrial-ai-landscape.md) |

LISA does not rebuild what exists — gym-class RL environments, physics simulators, and training frameworks are composed as substrates. What they lack is what LISA adds: independent oracles, executable evidence, and the data-manufacturing loop for consequential industrial and scientific domains.

### Domain wedges

| Domain | Oracle substrate | State |
|---|---|---|
| Infrastructure configuration | Structural + fixture-specific verifiers (GHA, Dockerfile, Kubernetes, OpenTofu) | **Shipped** — 8-fixture suite |
| Manufacturing design (CAD) | `lisa.cad` — geometric verification on a real OpenCASCADE kernel: interference, coaxiality, clearance, face-mate, dimension, insertion | **Shipped** |
| Semiconductor process/equipment | SEMI standards map, APC/FDC evidence base, virtual metrology | Research — [standards](docs/semiconductor-equipment-standards.md) · [evidence](docs/semiconductor-equipment-ai-evidence.md) |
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
5. **Scale out** — vLLM/SGLang serving; NeMo Fabric/Helix/Relay converge on the same environment–oracle–evidence separation

## Documentation map

| Document | Contents |
|---|---|
| [docs/c4-architecture.md](docs/c4-architecture.md) | Visual architecture: system context, container, component views |
| [docs/training-loop-architecture.md](docs/training-loop-architecture.md) | Evidence → datasets → training → pass^k promotion |
| [docs/agent-posttraining-applied.md](docs/agent-posttraining-applied.md) | Verification-filtered SFT, correction-pair DPO, RLVR mechanics |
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

## Maintainer and contact

Built and maintained by **Yunseop Im** — applied AI engineer. Evaluating this work or want to use it: [linkedin.com/in/yunseop-im-207a7215a](https://www.linkedin.com/in/yunseop-im-207a7215a/) · [tristayunsub@gmail.com](mailto:tristayunsub@gmail.com).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) — issues and PRs, proposal tiering for contract changes, verification evidence as the merge bar. Apache-2.0. `SECURITY.md` for vulnerability reporting.
