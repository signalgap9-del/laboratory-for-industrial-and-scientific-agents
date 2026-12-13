# Research backlog — verified-evidence checklist

Working contract: every item ends with verified primary sources (DOI-resolved, author-vetted) written into the relevant docs. No implementation from memory. Status: `[ ]` open, `[~]` partial, `[x]` done.

## A. Semiconductor equipment data modeling (highest priority)

- [x] A1. SEMI standards map verified — SECS/GEM vs EDA two-channel, E120/E125/E164, ISA-95 correction → `docs/semiconductor-equipment-standards.md`
- [x] A2. E120 CEM object hierarchy in detail — equipment/module/submodule types, parameters, events, state machines. Sources: SEMI E120 spec (paywall — check library/patent citations for structure), Cimetrix EDA documentation series, PEER Group technical papers
- [x] A3. Patents on equipment data models and process control — target assignees: Applied Materials, Lam Research, KLA, ASML, Tokyo Electron. Search: Google Patents for "equipment data acquisition", "fault detection classification semiconductor", "run-to-run control" — patents reveal production architecture papers don't
- [x] A4. FDC/VM production papers — multivariate SPC in fabs (Hotelling T², PCA/SPE implementations), virtual metrology accuracy studies. Vet authors: university fabs-imbedded groups (e.g., UC Berkeley, UT Austin), PDF Solutions, Lam/Applied/KLA research arms
- [x] A5. Wet process/cleaning equipment specifics — the mid-tier Korean maker domain: what data these tools emit, what failure modes matter, published process-control research for cleaning/coat-develop tracks
- [x] A6. Chamber matching / tool-to-tool variation literature — statistical methods used in production

Completed in this pass: A3–A6 (patents, FDC/VM, wet process, chamber matching), B2 (OPC UA), C1–C3 (optimization/simulator/RL evidence) — all consolidated in `docs/semiconductor-equipment-ai-evidence.md`. C1 folded into the wet-process/optimization evidence there.

## B. Ontology and data modeling depth

- [x] B1. IOF-Core / BFO usage in manufacturing — Airbus OntoCommons case depth check: what they axiomatized vs what stayed informal
- [x] B2. OPC UA companion specifications vs SEMI overlap — what equipment makers actually deploy
- [x] B3. QIF (Quality Information Framework) deep read — NIST measurement/quality data model; precision-schema design reference
- [x] B4. Existing equipment-ontology open implementations audit — anything reuse-able before writing our own schema

## C. Process/manufacturing methods research (papers + patents)

- [x] C1. Recipe optimization production evidence beyond AppliedPRO — additional verified cases with numbers
- [x] C2. Surrogate/digital-twin of process chambers — published validated simulators usable as oracle substrates (license-checked)
- [x] C3. RL in production control — honest inventory of what has actually shipped vs simulation-only claims
- [x] C4. Manufacturing-methods patents in cleaning/wet process — how process knowledge is encoded in patents (recipes, parameter windows, constraints)

## D. Architecture implementation prep

- [ ] D1. Ontop + Graal hands-on read — APIs, mapping formats (R2RML), what their correctness evidence looks like
- [ ] D2. pySHACL validation semantics — closed-world nuances, performance characteristics
- [ ] D3. Palantir OSDK generated-client pattern — how per-ontology typed interfaces are generated, applicable design
- [x] D4. P0–P3 implementation inventory into ROADMAP.md as committed milestones

## E. Currency maintenance

- [ ] E1. Monthly re-verification pass: frontier model/agent benchmark shifts, new scientific-agent benchmarks, SEMI standards revisions — date-stamped updates only
## F. Lithography/metrology inverse-problems depth (identified gap, 2026-12-13)

Coverage hole found on audit: prior passes covered process equipment/etch/clean but NOT the lithography-metrology inverse-problems literature where ASML-grade research lives. Known structure now mapped:

- ASML research publishes mainly in SPIE proceedings, not journals — different venue than searched so far
- Inverse electromagnetics for EUV mask metrology: TU Delft Optics group with ASML as industrial partner (scatterometry inverse reconstruction, ptychography phase retrieval) — literally inverse problems as the industrial workhorse
- ASML holistic lithography loop: scanner model + computational lithography + YieldStar scatterometry calibration, closing the loop on wafer data (SPIE 10.1117/12.898955, 10.1117/12.918028, 10.1117/12.917516)
- Industry-academia structure: imec-ASML joint labs (Advanced Patterning Center, high-NA EUV lab, ~30yr collaboration); Albany NanoTech with IBM/AMAT/TEL/ASML/Lam as on-site partners; IBM+Applied+CNSE virtual-laboratory process modeling program
- imec scale: 5,500 researchers, $5B+ pilot line — the ecosystem where equipment research actually happens

- [ ] F1. SPIE computational lithography survey — SMO/ILT inverse problem formulations, what math ASML-grade teams actually use
- [ ] F2. Scatterometry inverse reconstruction — regression schemes, sensitivity analysis, phase retrieval literature (TU Delft optics group lineage)
- [ ] F3. Model calibration loop architecture — how YieldStar-style metrology closes the loop with scanner/computational-litho models (the calibration-feedback pattern relevant to oracle design)


## Conference-grade research charter — equipment sensors + AI, and ontology maturity (queued, supersedes P1 ontology slice)

User directive 2026-12-13: before implementing the ontology slice, learn — at "attended the conference" depth — what the semiconductor-equipment world actually does with sensors + AI, and how mature their ontology work really is. Output feeds resume gap analysis (vs ASML/Tesla-tier industrial AI roles), blog artifacts, and the lisa domain-wedge sequence. No surface-level search summaries; primary sources only, dated, per the verified-literature rule.

### R1. What equipment makers actually do with sensors + AI (state of practice, not marketing)
- FDC/APC as deployed: sensor topology on etch/deposition/litho tools (what signals: RF, OES, pressure, temperature, vibration, endpoint interferometry), sampling rates, trace-data infrastructure (SEMI EDA/E120/E125/E164 freeze-frame and trace collection), who runs what in production.
- Virtual metrology: deployed VM architectures, accuracy evidence, drift handling, which use cases survived contact with production vs died in pilot.
- Chamber matching / predictive maintenance / RL process control: what is real in production (evidence-grade) vs vendor keynote. ASML/AMAT/Lam/KLA/TEL public engineering sources, SPIE/ASMC/SEMICON proceedings, patents.
- Where the failures are: unlabeled fault data scarcity, recipe/chamber drift, unverifiable model outputs — the openings where verification-first agent infrastructure is the missing layer.

### R2. Ontology maturity in the equipment/manufacturing world
- Do equipment makers run ontology programs at all? Levels: (0) none/flat tags, (1) taxonomies/data dictionaries (SEMI EDA models), (2) formal ontologies (OntoSTEP, IOF/BFO, QIF), (3) operational ontologies driving actions (Palantir-pattern). Who is at which level — evidence.
- Academic/NIST state: IOF Core, MSDL, OntoSTEP maintenance status; SEMI E164 EDA ontology-ish models; whether anyone couples SHACL-style constraint checking to equipment data.
- The gap thesis: if the industry sits at level 1-2 with static models, then "operational ontologies as verifiers for agents" (level 3) is genuinely uncontested territory — validate or refute this before writing the P1 slice.

### R3. Resume gap analysis vs ASML/Tesla-tier industrial-AI roles
- Pull actual senior/staff industrial-AI job specs (ASML, Applied Materials, Lam, KLA, Tesla manufacturing AI, plus Flow Engineering/Palantir-grade) — required depth in inverse problems, numerical optimization, simulation, large-scale training.
- Map user's demonstrated evidence against each requirement; write the lisa positioning so the repo demonstrably fills the honest gaps.

Rules: every claim dated + primary-sourced into docs/math-and-literature-map.md or the evidence docs before use in any public artifact. Output artifacts: update docs/semiconductor-equipment-ai-evidence.md (R1), new or updated ontology docs (R2), blog article candidates (R1/R2 synthesis), resume revision guidance (R3).

## EXECUTED — rename to LISA (2026-12-13, completed same day)

**LISA — Laboratory for Industrial and Scientific Agents.** Rejected: the original repo name (junior sound), crucible (taken: codepawl/crucible), verified-agents, SAFE (user chose LISA over it). Rationale: plain descriptive acronym in the terminal-bench/harbor ecosystem naming family; carries applied-research-lab identity for industrial + scientific agent domains; discoverable by FDE/applied-AI/research-engineer audiences and hiring CTOs.

Status: executed — repository, package, CLI, and schema IDs renamed; the standalone CAD verifier was absorbed as src/lisa/cad and its original repository was removed.

### R4. Physical AI — belief-state estimation under partial observability (queued 2026-12-13, user directive)

Physical AI agents (robots, autonomous vehicles, lab automation) act on incomplete sensor data in an uncertain world. The belief model is the agent's probabilistic state representation — what the world plausibly is right now — maintained through the prediction–correction loop: predict the next state from the world model and intended action, then correct against fresh observations (Bayesian updating; POMDP framing).

Why it belongs in LISA's research program:

- The control plane's evidence model is the same shape: a belief about artifact correctness is updated by independent oracle observations, with provenance instead of vibes. Verified evidence is a correction step with machine-checkable provenance.
- Industrial/scientific agents operate exactly the partial-observability regime: chamber state inferred from sensor traces, assembly state inferred from measurements, process drift inferred indirectly.
- Open question: how do oracle-verified evidence bundles compose with probabilistic belief updating — can verification verdicts serve as the correction step's observations with calibrated confidence, and can belief states become first-class citizens in the evidence schema?

Literature anchors to establish before implementation per repo rules: POMDP planning lineage, world-model literature, Bayesian filtering (Kalman/particle), plus the physical-AI agent frameworks now emerging. Live-verify current frameworks before citing — the field moves monthly.

## R5 — Autonomous agents (charter)

Proactive, always-on agents in the Reflexion lineage — persistent runtimes with
episodic memory, guardrail layers, and self-correcting loops. Core questions and
the curated primary-source set live in
[autonomous-agents-curation.md](autonomous-agents-curation.md). Reference
substrates studied, not rebuilt: prime-agent, deepagents, Claude Code/Codex
harnesses. The load-bearing hypothesis: oracle-verified corrections are the
machine-checkable counterpart of reflexive feedback, and verification decides
which autonomy classes are safe to train.

**Positioning note (December 2026):** Palantir's published AutoResearch +
Fine-Tuning Ontology runs the evidence→mixture→recipe→promotion loop inside
Foundry. LISA is the open control plane for the same loop — structural
correspondence, composable open substrates, institution-owned artifacts.
