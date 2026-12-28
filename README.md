# LISA

LISA is an offline-first verification control plane for engineers and researchers building industrial or scientific agents. Bring your own model or agent runtime, let independent domain verifiers decide correctness, and use the resulting replayable evidence to post-train the model.

[Quickstart](#quickstart) · [How it works](#how-it-works) · [Interfaces](#interfaces) · [Documentation](#documentation) · [Contributing](CONTRIBUTING.md) · [Apache-2.0](LICENSE)

Contact: signalgap9@gmail.com — collaboration, research conversation, and domain-pack proposals welcome.

[![ci](https://github.com/signalgap9-del/laboratory-for-industrial-and-scientific-agents/actions/workflows/ci.yml/badge.svg)](https://github.com/signalgap9-del/laboratory-for-industrial-and-scientific-agents/actions/workflows/ci.yml)

Status: alpha. The executable fixture suite covers infrastructure-configuration repair. `lisa.cad` implements geometric CAD constraint verification through the Python API. The post-training loop ships a recursive improvement driver: strict-improvement promotion, per-round contamination guards, hash-chained evidence, and termination when the gate rejects. Operational ontologies and additional scientific domain packs are active research directions documented in `docs/`.

## The bet

Frontier labs now merge codebases written mostly by agents, and their own published data says what breaks next: volume is not correctness, coordination overhead is real, and humans still hold every decision that matters because nothing else can tell a good self-modification from a plausible one. The missing layer in agentic systems is not orchestration — orchestration is a commodity. It is proof: a gate that a self-improving system cannot argue with.

LISA is built around that gate. A candidate improvement — a patch, a checkpoint, a new behavior — is promoted only when independent verifiers prove strict improvement on held-out tasks the training data never touched. Regression terminates the recursion; the loop halts when improvement halts. Every round leaves hash-chained, replayable evidence. Train/eval contamination is a hard error, not a warning.

The direction this points: domain agents that recursively improve under their domain's own physics. A CAD agent whose proposals are checked against geometric constraint solvers, iterating until the gate stops it. A semiconductor-equipment agent whose recipe adjustments are verified against operating envelopes and interlock constraints, improving round over round on frozen equipment traces. Not an agent that sounds right — an agent whose improvement curve is a machine-checked artifact. That is what self-improvement looks like when it is engineered rather than narrated.

What exists today is the control plane: offline-first verification, replayable evidence, post-training dataset construction with contamination guards, and a recursive driver with gate-controlled termination. What is being built on top of it are the domain packs — CAD geometry, equipment operations — where the oracle is physics and standards rather than test assertions.

## Quickstart

Requires Python 3.11 or newer.

```bash
python -m pip install -e .
lisa demo --out .lisa/demo
```

Example output, with the run id abbreviated:

```text
lisa demo: status=solved
task=dockerfile-latest-no-user iterations=1
evidence=.lisa/demo/dockerfile-latest-no-user-…/evidence.json
report=.lisa/demo/dockerfile-latest-no-user-…/report.md
The deterministic mock proposed a patch; the independent verifier decided the result.
```

Run the offline fixture suite:

```bash
lisa run --suite fixtures/infra-config --out .lisa/suite
```

```text
lisa suite: tasks=8 solved=8
summary=.lisa/suite/suite-summary.json
report=.lisa/suite/suite-report.md
```

Each run writes one evidence bundle per task under `.lisa/suite/bundles/`. In a Bash-compatible shell, select the first bundle and pass it to the replay and sync commands:

```bash
bundle=$(find .lisa/suite/bundles -mindepth 1 -maxdepth 1 -type d | sort | head -n 1)
lisa replay "$bundle" --out .lisa/replay
lisa sync --bundle "$bundle" --store .lisa/store
```

`lisa replay` rechecks bundled artifacts with the installed verifier code. The replay path is provider-free and offline. `lisa sync` copies a sealed bundle to local storage. With the `s3` extra, the same command writes to `s3://` artifact stores.

## What a run records

![Terminal capture of the offline demo, eight-fixture suite run, oracle generation, and provider-free replay](docs/media/terminal-demo.svg)

An evidence bundle is a directory of inspectable artifacts. It contains:

- the embedded task specification and input manifest;
- original inputs, final files, and unified diffs for iterations that produced patches;
- verifier checks, measured evidence, final status, timing, provider metadata, and runtime environment metadata;
- SHA-256 hashes for declared artifacts and replay instructions.

Replay validates those hashes, reconstructs the embedded task, and verifies `artifacts/final` again. Schema identifiers are versioned under `schemas/` and printed by `lisa schema list`.

## How it works

![LISA control plane: solver proposal, independent verification, replayable evidence, and post-training feedback](docs/media/control-plane.svg)

1. `task.yaml` declares the goal, input files, verifier expectations, and iteration budget. Solver-facing inspection omits verifier expectations.
2. A provider returns a unified diff. The built-in provider paths are the deterministic offline mock, an OpenAI-compatible endpoint, and external coding-agent CLIs.
3. The runner validates the patch, applies it inside the copied workspace, and runs the independent verifier against the resulting files.
4. The runner writes the evidence bundle. Replay validates artifact integrity and recomputes the verdict from bundled files.

The verifier is the oracle: code outside the solver produces the correctness verdict.

### Repository map

| Path | Responsibility |
|---|---|
| `src/lisa/runner.py` | Bounded proposal, patch, verification, and evidence loop |
| `src/lisa/providers/` | Mock, OpenAI-compatible, Claude Code, Codex, and custom-command provider adapters |
| `src/lisa/patch.py` | Conservative unified-diff parsing, path safety, and patch application |
| `src/lisa/verifiers/` | Dockerfile, GitHub Actions, Kubernetes, OpenTofu, and numeric verifier implementations |
| `src/lisa/evidence.py`, `src/lisa/replay.py` | Evidence construction, artifact integrity, and provider-free replay |
| `src/lisa/loop/` | Dataset construction, backend ports, train/eval separation, and pass^k promotion logic |
| `src/lisa/mcp/` | Standard-library MCP server over stdio |
| `src/lisa/storage/`, `src/lisa/sync.py` | Local and S3-compatible artifact-store adapters |
| `src/lisa/hub/` | Hugging Face snapshot, dataset, and provenance-card helpers |
| `src/lisa/cad/` | Geometric CAD verification oracle built on build123d and OpenCASCADE |

## Bring your own model or agent runtime

Model choice is explicit. To use an OpenAI-compatible endpoint, provide both the base URL and the model:

```bash
lisa run --task fixtures/infra-config/dockerfile-latest-no-user \
  --provider openai-compatible \
  --openai-base-url http://127.0.0.1:8000/v1 \
  --openai-model <model-name>
```

The adapter sends the solver-visible task and workspace files, then accepts one unified diff as the proposal. Claude Code, Codex, and custom external commands use the same runner and verifier path through `ExternalCLIProvider`. See [examples/README.md](examples/README.md) for runnable provider examples.

## Post-training loop

`lisa loop` turns evidence into training artifacts. It collects verifier-passed final patches as positive examples, pairs failed attempts with verified corrections, writes a provenance-hashed dataset, checks train/eval separation at task granularity, and records checkpoint, evaluation, configuration, and artifact digests in loop evidence.

A candidate endpoint is promoted only when measured pass^k strictly improves over the supplied baseline. Offline mock backends exercise the pipeline locally. Real backends are supplied through `--backend-config`; `runpod/` contains reference training scripts that use TRL and PEFT for SFT, a 4-bit QLoRA option, and optional DPO, plus serving and evaluation configuration for vLLM.

See [docs/training-loop-architecture.md](docs/training-loop-architecture.md) and [runpod/RUNBOOK.md](runpod/RUNBOOK.md).

## Implemented verification domains

| Domain | Implementation | Evidence |
|---|---|---|
| Infrastructure configuration | Eight repair fixtures across Dockerfile, GitHub Actions, Kubernetes, and OpenTofu | `fixtures/infra-config/` · [tests/test_verifiers.py](tests/test_verifiers.py) · [docs/oracle.md](docs/oracle.md) |
| Manufacturing design geometry | `lisa.cad` checks interference, clearance, coaxiality, face mating, dimensions, and insertion paths | [tests/test_cad_verify.py](tests/test_cad_verify.py) |
| Semiconductor equipment operations | `lisa.equipment` implements an SEMI-standard (E10/E120/E125-shaped) equipment ontology, validated action registry, and a perceive-propose-validate-execute agent loop with LLM and deterministic providers. Envelope-violating actions are structurally rejected, including solver-checked coupled envelope violations; approval-class actions stage for humans | [tests/test_equipment.py](tests/test_equipment.py) · [docs/equipment-agent-v0.md](docs/equipment-agent-v0.md) |

Install the CAD dependency set with `python -m pip install -e ".[cad]"`.

Run the semiconductor equipment agent demo — offline, deterministic, no API keys:

```bash
python -m lisa.equipment.demo
```

```text
[3] AGENT TURN -- perceive -> reason -> propose -> validate -> execute/reject
    perception      : 1 active alarm(s), 10 trace summaries
    propose         : acknowledge_alarm WETBENCH01/CHEM_BATH1/HEATER1 {'alarm_id': 'ALM-0042'}
    validate        : EXECUTED -- inside envelope, authority AUTO
    propose         : adjust_setpoint WETBENCH01/CHEM_BATH1 {'parameter': 'bath_temp_setpoint_c', 'value': 64.89}
    validate        : EXECUTED -- inside envelope, authority AUTO

[4] ADVERSARIAL PROPOSAL -- bad actor demands 999C setpoint
    validate        : REJECTED -- value 999.0 outside envelope [20.0, 85.0]
    setpoint now    : 64.89C (unchanged -- rejection is structural, not advisory)

[4b] SPEC VIOLATION -- 76C passes every independent range, violates the coupled window
    validate        : REJECTED -- envelope spec violation (z3): sc1_temp_concentration_window
      verdict       : sc1_temp_concentration_window      violated     [z3, provenance=engineer_declared]
      verdict       : productive_temp_ceiling            inactive-state [z3, provenance=engineer_declared]
      verdict       : setpoint_cooldown                  satisfied    [z3, provenance=manual]
```

The synthetic fixture is a wet-cleaning bench (SC-1 bath, UPW rinse, N2 spin-rinse dryer) with a heater-degradation scenario. The same loop accepts any OpenAI-compatible endpoint through the LLM provider adapter, so envelope-violation and parse-failure rates can be measured per model on frozen scenarios.

![Domain map: implemented infrastructure and manufacturing-design verification beside semiconductor, optics, materials, and biology research directions](docs/media/hero.svg)

Blue nodes mark implemented verification domains. White nodes mark research directions.

## Research program

![Research program maturity across verification depth, post-training, operational ontologies, and physical AI](docs/media/research-program.svg)

Current research lanes cover SHACL shapes as executable verifiers, operational ontologies for industrial systems, semiconductor process and equipment oracles, belief-state estimation, and verification for autonomous agents. Design work starts from dated primary sources. [docs/math-and-literature-map.md](docs/math-and-literature-map.md) records the literature behind implemented mechanisms, and [docs/research-backlog.md](docs/research-backlog.md) tracks active questions.

## Interfaces

![Composition matrix for solvers, models, oracles, evidence, post-training infrastructure, and domains](docs/media/ecosystem-tree.svg)

- **CLI.** Subcommands cover demo, validation, inspection, runs, verification, replay, oracle generation, training loops, sync, and schema inspection. JSON mode uses the `lisa.cli-result/v1alpha1` envelope. `schema print` emits the schema document itself.
- **Python API.** `lisa.run_task`, `lisa.run_suite`, `lisa.verify_workspace`, and `lisa.replay_bundle` expose the core paths.
- **MCP.** `python -m lisa.mcp` exposes validate, inspect, verify, and run tools over stdio. Installation examples for Claude Code, Codex, and generic clients live in [src/lisa/mcp/install.md](src/lisa/mcp/install.md).
- **Artifact storage.** `lisa sync` writes to the local filesystem or `s3://` URIs. Install the S3 dependency set with `python -m pip install -e ".[s3]"`.
- **Hugging Face.** `lisa.hub` resolves pinned revisions, downloads snapshots, and publishes datasets with verification-provenance cards. Install the dependency set with `python -m pip install -e ".[hub]"`.
- **Container.** The root `Dockerfile` builds an OCI image with an offline smoke gate. The container workflow builds and exercises that image in CI.

## Documentation

| Document | Contents |
|---|---|
| [docs/architecture.md](docs/architecture.md) | Control-loop components, boundaries, and status derivation |
| [docs/c4-architecture.md](docs/c4-architecture.md) | System context, container, and component views |
| [docs/verifier-contract.md](docs/verifier-contract.md) | Oracle independence and verifier semantics |
| [docs/evidence-schema.md](docs/evidence-schema.md) | Evidence-bundle structure and replay contract |
| [docs/agent-posttraining-applied.md](docs/agent-posttraining-applied.md) | Verification-filtered SFT, correction-pair DPO, and RLVR mechanics |
| [docs/domain-pack-authoring.md](docs/domain-pack-authoring.md) | Fixture and domain-pack authoring contract |
| [docs/cross-agent-compatibility.md](docs/cross-agent-compatibility.md) | External-agent contract and acceptance checklist |
| [docs/security-model.md](docs/security-model.md) | Trust boundaries and isolation semantics |
| [ROADMAP.md](ROADMAP.md) | Milestones and compatibility work |

## Research program documents

The architecture and evidence base behind the domain-pack direction. These documents record verified sources, adopted/rejected decisions, and open problems — not aspirations.

| Document | Contents |
|---|---|
| [docs/equipment-ai-system-architecture.md](docs/equipment-ai-system-architecture.md) | Capstone: safety layering, validation cascade, data plane, oracle-native training — the whole system on one page |
| [docs/autonomous-research-architecture.md](docs/autonomous-research-architecture.md) | Autonomy ladder L0–L4, oracle-first principles, environment-foundry strategy, build order |
| [docs/jepa-and-latent-architectures.md](docs/jepa-and-latent-architectures.md) | Latent-space prediction architectures, the Lean-verified impossibility result, and the defenses that shape experiment design |
| [docs/prediction-and-world-models.md](docs/prediction-and-world-models.md) | Forecasting/world-models/surrogates/outcome-predictors, oracle-cost ordering, semiconductor-stack roadmap |
| [docs/control-hierarchies-and-realtime.md](docs/control-hierarchies-and-realtime.md) | Action chunking, real-time control illusion, supervisory timescales, orchestrated robot policies |
| [docs/learned-control-landscape.md](docs/learned-control-landscape.md) | Equipment learned-control literature, open robot-learning stack, zero-shot sim-to-real evidence |
| [docs/model-hardware-standard.md](docs/model-hardware-standard.md) | Anthropic/Janelia/Arm hardware-agent standard — validation of control-hierarchy and safety-as-architecture theses; agent-facing interface vs SECS/GEM substrate positions |
| [docs/r2s2r-evaluation-analysis.md](docs/r2s2r-evaluation-analysis.md) | InSpatio-R2S2R reproduction (CPU-only, both public gates passed) — verifier-pattern convergence, agent-written-control evidence, transfer to equipment-AI evaluation |
| [docs/china-dark-factory-operations.md](docs/china-dark-factory-operations.md) | Chinese dark-factory operations verified reality — 81% automation plus human exception layer, classical ML advisory/deterministic execution stack, implications for equipment AI |
| [docs/why-agents-operate-equipment.md](docs/why-agents-operate-equipment.md) | Why agents operating equipment pays — five gain mechanisms with dated evidence, where gains concentrate (change/exploration-heavy, not steady-state), documented boundaries |
| [docs/openhal-and-hardware-agent-ecosystem.md](docs/openhal-and-hardware-agent-ecosystem.md) | Open-source hardware-agent ecosystem — five-project convergence, OpenHAL safety-kernel design, envelope-vs-oracle gap analysis |
| [docs/iiot-data-plane-and-faction-analysis.md](docs/iiot-data-plane-and-faction-analysis.md) | IIoT data-plane layer map (OPC UA/Sparkplug/SECS-GEM/EDA as complementary layers, MES as consumer) + orchestration-vs-embodiment bifurcation analysis |
| [docs/weight-space-programming.md](docs/weight-space-programming.md) | Weight-space programming — mechanism, measured limits, fourth way to write the bottom control layer, gradient-free post-training axis, small-model CAD specialization candidate |
| [docs/semiconductor-process-and-equipment-map.md](docs/semiconductor-process-and-equipment-map.md) | Semiconductor process/equipment domain reference — process loop, instrumentation points, FDC/APC/R2R placement, GEM/EDA overlay, equipment-maker worldview |
| [docs/ml-boundaries-and-reward-hacking.md](docs/ml-boundaries-and-reward-hacking.md) | ML boundaries in industry, robotics as hybrid stack, reward-hacking structure — oracle quality as the battlefield |
| [docs/semiconductor-vision-inspection.md](docs/semiconductor-vision-inspection.md) | Semiconductor vision inspection — brightfield/darkfield vs e-beam physics, multi-stage ADC cascade, why ~83% of ML pilots stall before HVM |
| [docs/precision-machining-and-process-lines.md](docs/precision-machining-and-process-lines.md) | Precision machining of hard-to-cut SiC/ceramic parts (UAM), two-timescale PLC/CNC telemetry (10ms vs kHz), continuous electroplating dead-time control & digital-twin RL failure modes |
| [docs/fab-buyer-shift-and-ecosystem-signals.md](docs/fab-buyer-shift-and-ecosystem-signals.md) | 2026 verified signals — Samsung/SK hynix equipment-agent pull & GaiA A2A boundary, PDF Solutions inner-loop consensus, OPC Foundation MCP spec-vs-runtime split, Theta & WeightBench |
| [docs/frontier-build-stack-and-trace-agent.md](docs/frontier-build-stack-and-trace-agent.md) | Verified 2026 horizontal build stack (OpenAI Frontier/Agents SDK, Anthropic MCP code-execution, Google ADK 2.0, LeJEPA/LeWM as gated surprise-score verifier channel) & Trace-Agent Studio blueprint |
| [docs/vertical-integration-and-edit-stack.md](docs/vertical-integration-and-edit-stack.md) | Unified 6-layer vertical stack (L0–L5) across UAM, PLC/CNC telemetry, and continuous electroplating, G0–G4 deployment gates, EDIT (`2612.14417`) attribution correction, and Theta (`2612.25075`) practical usage |
| [docs/global-and-china-semicon-agent-ecosystem.md](docs/global-and-china-semicon-agent-ecosystem.md) | License-audited global & Chinese semiconductor-equipment agent map (`twin-data-collector`, `iaiops-fab`, `secs-gem-host`, `SemiFA`, `SemiKong`, Getech/SUPCON) + Google/Micron Prover–Verifier RCA (`2612.19555`) & `VPEvolve` Skill Bank |
| [docs/training-methods-map.md](docs/training-methods-map.md) | RLVR/GRPO/async RL/distillation/Muon — framework mapping and forbidden list |
| [docs/frontier-recipes-and-prior-art.md](docs/frontier-recipes-and-prior-art.md) | Frontier post-training recipes from primary sources, physics-RLVR prior art, whitespace analysis |
| [docs/secure-deployment-architecture.md](docs/secure-deployment-architecture.md) | Air-gap taxonomy, egress control, Purdue/IEC 62443, IDMZ broker pattern |

## Development

```bash
python -m pip install -e ".[dev,test]"
python -m pytest
ruff check --no-cache src tests runpod examples/fake_external_agent.py
python -m compileall -q src/lisa
python tools/render_readme_figures.py
```

The test suite, deterministic mock provider, fixture suite, and replay paths run offline. Generated `.lisa/` output is local evidence and belongs outside commits.

Contributions are welcome through [CONTRIBUTING.md](CONTRIBUTING.md). Contract-sensitive changes use the documented proposal process, and verifier changes require demonstrated verdicts. Report security issues through [SECURITY.md](SECURITY.md).

## License

Apache-2.0. See [LICENSE](LICENSE). Citation metadata lives in [CITATION.cff](CITATION.cff).
