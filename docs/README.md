# LISA Documentation & Research Wiki

Structured index of the architecture contracts, verified primary-literature analyses, and engineering decision records in `docs/`. Every domain-research document follows the project constitution in [math-and-literature-map.md](math-and-literature-map.md): verified primary citations only, explicit limitations, and strict separation between implemented behavior and open research.

---

## 1. Core Control Plane & Contracts

- [architecture.md](architecture.md): Core LISA runtime boundary, task/solver/verifier separation, workspace isolation
- [c4-architecture.md](c4-architecture.md): C4 system context and container view
- [verifier-contract.md](verifier-contract.md): Independent verifier contract and verdict schema
- [evidence-schema.md](evidence-schema.md): SHA-256 hash-chained replayable evidence bundle format
- [oracle.md](oracle.md): Generated oracle verification results
- [domain-pack-authoring.md](domain-pack-authoring.md): Authoring new domain packs and verifiers
- [provider-adapters.md](provider-adapters.md): Solver/LLM provider adapter contract
- [cross-agent-compatibility.md](cross-agent-compatibility.md): MCP and cross-agent integration (Claude Code, Codex, Devin)
- [security-model.md](security-model.md) & [secure-deployment-architecture.md](secure-deployment-architecture.md): Threat model, isolation, and air-gapped deployment patterns
- [verification-and-typelevel-enforcement.md](verification-and-typelevel-enforcement.md): Machine-enforced architectural and type-level invariants
- **[agent-context-engineering-canon.md](agent-context-engineering-canon.md)** *(2027-01-01)*: Verified context-management canon (EMNLP 2026 compression survey F1/F2/F3 failure modes, 11-harness source-code anatomy, MemGPT/CoALA memory architectures) framed as agent reliability: epistemic vs behavioral axes and why domain agents are not coding agents
- [maintainer-workflow.md](maintainer-workflow.md): Issue + PR governance and proposal discipline

## 2. Equipment Operations, CNC Control & Semiconductor Manufacturing

- **[cnc-equipment-agent-control-and-ontologies.md](cnc-equipment-agent-control-and-ontologies.md)** *(2026-12-31)*: L0–L1 signal/PLC control vs. L2 supervisory MCP/OPC UA/AAS agent operation, Haas CNC G-code safety-deletion proof, and exact ontology/KG boundaries across 2025–2026 papers
- **[equipment-timeseries-ml-training-and-deployment.md](equipment-timeseries-ml-training-and-deployment.md)** *(2027-01-01)*: Verified CIRP/MSSP/IEEE canon on how FDC, tool-wear, and RUL models are actually trained and deployed: two-plane sampling architecture, T2/SPE canon, cross-condition generalization as the unsolved core, label economics, and production usage patterns
- **[equipment-ml-evaluation-protocols.md](equipment-ml-evaluation-protocols.md)** *(2027-01-01)*: Evaluation without self-deception: Kim AAAI 2022 point-adjust scandal, Tatbul NeurIPS 2018 range-based precision/recall, trajectory/condition-level split discipline, RUL asymmetric scoring and alpha-lambda, FAR-constrained FDC evaluation, and the open-source verification harness stack
- **[production-agent-deployment-evidence.md](production-agent-deployment-evidence.md)** *(2027-01-01)*: What industry actually runs in production, tiered by evidence quality: Samsung Defect Agent and deployed technician assistant (with hallucination admission), Intel Foundry 4-phase read-only ablation pilot, Infineon honest-PoC, TAMKO/Rockwell/Toyota manufacturing deployments, Waymo peer-reviewed safety methodology as the evaluation gold standard, the convergent 5-point production architecture, and the unfilled verified-actuation frontier
- [precision-machining-and-process-lines.md](precision-machining-and-process-lines.md): Ultrasonic-assisted machining of SiC/ceramics/quartz, two-timescale CNC/PLC telemetry, continuous process-line dead-time control
- [equipment-agent-v0.md](equipment-agent-v0.md) & [equipment-ai-system-architecture.md](equipment-ai-system-architecture.md): Implemented equipment-operations agent loop and system architecture
- [control-hierarchies-and-realtime.md](control-hierarchies-and-realtime.md) & [vertical-integration-and-edit-stack.md](vertical-integration-and-edit-stack.md): L0–L5 control-hierarchy placement and deployment gates
- [semiconductor-equipment-standards.md](semiconductor-equipment-standards.md): SEMI E120/E125/E164, SECS/GEM vs. EDA, OPC UA, MTConnect
- [semiconductor-process-and-equipment-map.md](semiconductor-process-and-equipment-map.md) & [semiconductor-equipment-ai-evidence.md](semiconductor-equipment-ai-evidence.md): Equipment landscape, patents, FDC/SPC evidence
- [semiconductor-vision-inspection.md](semiconductor-vision-inspection.md): Vision inspection in semiconductor/equipment contexts
- [iiot-data-plane-and-faction-analysis.md](iiot-data-plane-and-faction-analysis.md): Standards-first IIoT data planes and ecosystem analysis
- [why-agents-operate-equipment.md](why-agents-operate-equipment.md) & [equipment-ml-and-palantir-pattern.md](equipment-ml-and-palantir-pattern.md): Operational rationale and Foundry-style object/action patterns
- [global-and-china-semicon-agent-ecosystem.md](global-and-china-semicon-agent-ecosystem.md), [china-dark-factory-operations.md](china-dark-factory-operations.md), [fab-buyer-shift-and-ecosystem-signals.md](fab-buyer-shift-and-ecosystem-signals.md): Ecosystem and industrial deployment signals

## 3. Ontologies & Semantic Grounding

- [ontology-engineering-foundations.md](ontology-engineering-foundations.md): First-order logic, Datalog, OBDA, chase/decidability foundations
- [industrial-ontology-agent-design.md](industrial-ontology-agent-design.md): Industrial ontology design for operational agents
- [ontology-grounded-environments.md](ontology-grounded-environments.md): SHACL validation and ontology-backed verification environments
- [ontology-verification-landscape.md](ontology-verification-landscape.md): Survey of ontology verification tooling and standards

## 4. Post-Training, RLVR & Execution-Verified Learning

- **[icml2026-execution-verified-hardware-agents.md](icml2026-execution-verified-hardware-agents.md)** *(2026-12-31)*: ICML 2026 `LLM4Cov` (UCSD/NVIDIA) and `Rule2DRC` (SNU/Samsung) + `Agentic-IC3` mapped directly to LISA's verifier-filtered offline post-training loop
- [agent-posttraining-applied.md](agent-posttraining-applied.md): SFT/QLoRA/DPO/RLVR methods and pass^k reliability evaluation
- [training-loop-architecture.md](training-loop-architecture.md) & [training-methods-map.md](training-methods-map.md): Recursive improvement loop, contamination gates, and method tradeoffs
- [ml-boundaries-and-reward-hacking.md](ml-boundaries-and-reward-hacking.md): Proxy exploitation and reward-hacking failure modes
- [moe-posttraining-plan.md](moe-posttraining-plan.md) & [model-hardware-standard.md](model-hardware-standard.md): Open-weights serving and post-training compute baselines

## 5. World Models, Robotics, Weight/Latent Programming & Frontier Ecosystem

- **[latent-space-programming.md](latent-space-programming.md)** *(2026-12-31)*: CMU / Skild AI Latent-Space Programming analysis, comparison with Weight-Space Programming, verified limits, and LISA implications
- [weight-space-programming.md](weight-space-programming.md): MIT WSP discovery, replication, WEBench, tractor controller study, and small-model CAD specialization candidate
- [jepa-and-latent-architectures.md](jepa-and-latent-architectures.md): JEPA-family latent world models evaluated as measurable surprise verifiers
- [world-models-landscape.md](world-models-landscape.md) & [prediction-and-world-models.md](prediction-and-world-models.md): World-model landscape and verification criteria
- [r2s2r-evaluation-analysis.md](r2s2r-evaluation-analysis.md): CPU-only InSpatio-R2S2R MuJoCo reproduction and latency-gate audit
- [learned-control-landscape.md](learned-control-landscape.md): Learned vs. classical control boundaries
- [openhal-and-hardware-agent-ecosystem.md](openhal-and-hardware-agent-ecosystem.md): Open hardware-agent ecosystem survey
- [autonomous-agents-curation.md](autonomous-agents-curation.md), [autonomous-research-architecture.md](autonomous-research-architecture.md), [frontier-build-stack-and-trace-agent.md](frontier-build-stack-and-trace-agent.md), [frontier-recipes-and-prior-art.md](frontier-recipes-and-prior-art.md), [scientific-industrial-ai-landscape.md](scientific-industrial-ai-landscape.md), [component-selection.md](component-selection.md)

## 6. Research Constitution & Backlog

- [math-and-literature-map.md](math-and-literature-map.md): Component → mathematics → verified primary-literature constitution
- [research-backlog.md](research-backlog.md): Verified-evidence research checklist
