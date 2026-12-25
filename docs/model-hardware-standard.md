# Model Hardware Standard (MHS) — analysis and position

Status: analysis v1, 2026-12-26. Records what MHS verifiably is, what it validates or disrupts in this program's theses, and the positions adopted. Primary sources only; every external claim carries its date.

## 1. Verified facts

- **2026-08-27** — Anthropic opened the MHS research preview: a shared specification for AI agents to safely operate physical devices, developed with HHMI Janelia Research Campus. Access by application; the stated intent is to open-source the standard after the preview. Model-agnostic; any agent harness can access it via standard protocols including MCP. Source: https://www.anthropic.com/news/model-hardware-standard-research-preview
- **2026-12-16** — Arm announced as co-developer. Arm's contribution: taking MHS from single devices to networked fleets (authorized agents discover and operate many devices across a network) and down to memory/power-constrained devices — the announcement's example is MHS running on the chip inside a temperature sensor, no relay computer needed. Source: https://www.anthropic.com/news/model-hardware-standard-arm
- Ecosystem named in primary sources (2026-08/12): Infineon (chip-level MHS compatibility), NXP (exploring), Universal Robots (agent-programmed robots within each robot's own safety limits), Doosan Robotics (robot-arm QA and multi-robot coordination tests), Tecan, QIAGEN, Automata, MBF Bioscience, Danaher (exploring), AWS (Strands Robots pre-release for preview participants). Lab users: Genentech, UW Baker/Pinglay, CMU (~3x faster dose-response experiments), HHMI Janelia (unified a microscopy rig that had relied on seven vendor programs), QuEra (laser stabilization inside quantum computers), Tetsuwan Scientific.
- Stated limitations in primary sources: works only with devices that have a programmable interface; the model's spatial/physical reasoning still requires expert oversight (Genentech example — foaming errors are physical failures, not software bugs, and researchers had to guide the model to that distinction). Independent reporting (R&D World, 2026-12) records Danaher's VP observing that custom MHS integration for 10-15 year-old instruments with deprecated APIs remains technically challenging for most lab teams.

## 2. Technical decomposition

From the preview post, MHS is four mechanisms:

1. **A standardized driver model.** Software translating between the agent host and the device, exposing simple read/write primitives ("get temperature", "set temperature"). Devices are discoverable in a standard format across networks — no bespoke per-pair translator.
2. **Natural-language tags compiled into a reference file.** Users — or an agent interviewing users — record machine characteristics that live in paper manuals or tacit knowledge (the announcement's example: the weight of a robot arm, needed to manipulate it safely). The driver compiles these into a reference file describing what the device can measure, what can be adjusted, and **what safety limits will be enforced**. This file is the agent's complete operating picture of a device it has never seen.
3. **Three control interfaces: MCP, CLI, and code files.** Orchestration across devices reduces to single statements; multi-device sequences can be packaged as code files.
4. **Agent-explores-then-compiles execution.** The documented usage pattern: the agent interacts with hardware exploratory (adjust laser, observe through camera, repeat), then packages what it learned into deterministic scripts that run as single commands — the agent does not reason inside fast or long-running loops.

## 3. Analysis against this program's theses

### Validated — externally, at the strongest available level

- **Control hierarchy** (`control-hierarchies-and-realtime.md`): Anthropic's own observed deployment pattern is exactly the boundary this program documented — slow reasoning above, deterministic compiled execution below, with the agent authoring the fast layer rather than inhabiting it. The laser-alignment example is the three-frequency separation in miniature.
- **Safety as architecture** (`equipment-ai-system-architecture.md`, commitment 1): safety limits are device-declared data in the standard itself, not model promises. The standard's authors independently converged on "the envelope is part of the machine description."
- **Self-describing equipment metadata** (commitment 4, and the channel-semantic-registry note in `jepa-and-latent-architectures.md`): the reference-file mechanism is a general version of what EDA/Interface A does for semiconductor tools. The thesis that machine-readable self-description is the leverage point is now the direction of the best-funded standardization effort in the space.
- **Tacit-knowledge capture as first-class input**: MHS explicitly routes paper-manual and tacit knowledge into machine-readable form, using an agent to interview the human. This is the same premise as the equipment-operations business context this program is aligned with.

### Complementary — the gap MHS does not close is this program's core

MHS standardizes the **operation interface**. Nothing in it decides correctness:

- A write that is inside declared limits can still be wrong for the process state. Static limit enforcement is not semantic validation; whether a command sequence is *correct* for this chamber state, this recipe step, this product — that judgment lives outside the standard. This is the oracle layer (`equipment-ai-system-architecture.md`, commitment 5) and it becomes *more* necessary as write-access widens, not less.
- Nothing in MHS grades learned behavior, filters training data, or gates model promotion. The entire post-training/verification control plane problem is untouched by it.
- **The trust boundary moves to tag provenance.** The reference file is only as true as the natural-language tags behind it, and those are written by users or by an agent interviewing users — unverified input by construction. A mis-calibrated safety limit in a tag is a miscalibrated envelope in the machine description. Who validates the tags? This is an open attack/failure surface the standard does not answer, and it is a concrete instance of the general rule: self-description helps only when someone checks the description against reality. A verifier over reference files — cross-checking declared limits against equipment documentation, observed behavior, or simulation — is a natural LISA-shaped component.

### Disruption pressure — what must be repositioned

- The standards-first data-plane thesis (`semiconductor-equipment-standards.md`, capstone commitment 4) was framed around SECS/GEM + EDA. That analysis stands — for semiconductor tools, the programmable interface an MHS driver would wrap *is* typically SECS/GEM, and the process semantics (recipes, events, context IDs) live there, not in generic read/write primitives. MHS does not carry process-semantics depth; it carries uniform access and declared limits. Position: **MHS is the agent-facing envelope candidate; SECS/GEM/EDA remain the equipment-native substrate.** An MHS driver for a semiconductor tool is a shim over SECS/GEM, not a replacement for it.
- Brownfield: the standard requires a programmable interface, and the legacy population (the Danaher critique) is exactly the installed base of semiconductor fabs. The retrofit/gateway problem is not solved by MHS; it is re-posed. Integration economics still decide what gets automated first.
- One tension to track honestly: MHS demonstrations run frontier hosted models (Claude) against physical equipment — the opposite pole from this program's small-self-hosted-models-inside-the-fence commitment (commitment 3). The standard is harness-agnostic, so there is no conflict in principle, but the *ecosystem's default shape* may normalize hosted-model operation of equipment in ways that do not transfer to air-gapped semiconductor customers. Watch how this develops; do not assume the lab-demo shape is the deployment shape.

## 4. Positions

**Adopted**

1. Track MHS as the leading candidate agent-facing equipment interface. When the specification is open-sourced, domain packs should be able to consume MHS-shaped reference files as equipment self-description input — same argument as the channel-semantic registry: generation-time cost is zero, retrofit cost is large. Tracegen metadata output should anticipate this shape (measurable quantities, adjustable parameters, enforced limits, natural-language characteristics).
2. Position LISA's verification layer explicitly as the complement to interface standards: interfaces decide *how* an agent acts on equipment; oracles decide whether the action was right. The stronger MHS becomes, the more valuable the independent gate is — this is the same argument structure as MCP-era tool verification, one layer down in the physical world.
3. Treat reference-file/tag validation as a research-grade open problem in this program's scope: verifying declared envelopes against independent sources (documentation, observed traces, simulation). Recorded in `research-backlog.md` candidates.

**Rejected**

1. Rewriting the data plane around generic read/write primitives. Process semantics stay in SECS/GEM/EDA shape; generic primitives are an access layer, not a semantic model.
2. Treating MHS adoption as near-term deployment reality for semiconductor customers. Preview-stage standard, brownfield constraints, air-gap mismatch with the hosted-model demo shape. Track, prepare, do not build against it yet.
3. Applying for research-preview access under an independent-researcher identity. Not viable. (Whether an employer-affiliated application makes sense is a decision for the user, not this document.)

## 5. Open questions

1. Where exactly are declared safety limits *enforced* — device-side driver, gateway, or agent discipline? The enforcement point determines the real safety architecture; the public material does not yet say. (If enforcement is advisory rather than structural, the "safety as architecture" convergence is weaker than it appears.)
2. What does the reference-file schema actually look like — typed fields vs free natural language? The answer decides how machine-checkable tags are, hence how much of tag validation can be automated.
3. How does fleet discovery handle authentication/authorization across a network — and does the security model survive contact with a fab's zone-and-conduit reality (IDMZ-equivalent segmentation)?
4. Does the open-source release include conformance tests? A standard with a conformance suite is implementable; without one it is a document. This determines when "MHS-shaped" output can be more than an anticipation.

## 6. Watch items

- Open-source release of the specification (stated intent, no date). Trigger for position 1 implementation.
- AWS Strands Robots public release — currently preview-participant-only.
- Whether any semiconductor equipment maker (as opposed to robot/lab-instrument vendors) appears in the partner list. That event would re-prioritize this document from watch to act.

## Sources

- https://www.anthropic.com/news/model-hardware-standard-research-preview (2026-08-27, updated 2026-12-16)
- https://www.anthropic.com/news/model-hardware-standard-arm (2026-12-16)
- https://modelhardwarestandard.com/ (accessed 2026-12-26)
- R&D World reporting on partner reactions (2026-12), used only for the Danaher legacy-instrument observation.
