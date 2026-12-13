# Industrial ontologies as agent tools — design base and curated literature

Curated research base for the operational-ontology wedge (R3) and its integration
with LLM agents. Sources: Palantir patents and engineering blog, ASML-lineage
computational lithography/metrology literature, CAD/PLM interoperability research.
Date-stamped December 2026. This document is implementation input, not a survey —
every section terminates in a design decision.

## Core architectural finding

**The ontology is exposed to agents as typed tools, not as documents.** Palantir's
own writing states the ontology "represents the decisions in an enterprise, not
simply the data" — data are the nouns, actions are the verbs, and agents use
data/logic/action primitives through an extensible tools paradigm. Patent
US12405983B1 ("Interacting with ontology-based databases using machine learning")
is exactly this structure: natural language → typed graph query/tool call →
ontology objects, links, actions → results returned.

This is not RAG over PDFs. The design order that follows from it:

1. Ontology v1 (objects, links, actions) → 2. read-only typed tools → 3. agent loop →
4. evaluation harness → 5. write actions + permissions → 6. fine-tune query
   generation only when tool-calling accuracy proves insufficient.

Fine-tuning comes last. Tool-calling + retrieval + evaluation first.

### The six required layers

| Layer | Contents |
|---|---|
| Typed tools | `search_objects(type, filter)`, `get_object(id)`, `traverse_links(id, link_type)`, `run_function(name, args)`, `execute_action(type, args)` — JSON Schema exposure, tool-call access only |
| Semantics | Units (mm/inch), enums, time/versioning/effectivity, object identity — without these the agent mistakes the same part for different objects |
| Permission-aware retrieval | Only objects/properties the caller may see; data, logic, actions, tool calls, memory, and telemetry under one security policy |
| Action validation + approval | Writes are schema-validated, invariant-checked, optionally human-gated; actions stage as scenarios before operational writeback |
| Lineage + memory | Which data version, which logic, which action — working/episodic/semantic/procedural memory on the ontology |
| Evaluation | Golden questions → expected object/answer sets; regression-tested accuracy on object class and link resolution |

For LISA, the evaluation row is the wedge: **oracle-verified evaluation of
ontology-mediated agent behavior is exactly what the control plane already does.**

## CAD/PLM ontology mapping

```text
Object: Part, CADModel, Drawing, Feature, Requirement, ChangeOrder,
        Supplier, Equipment, Process, FailureMode, Sensor, MaintenanceRecord
Link:   isVersionOf, hasGeometry, hasDrawing, hasRequirement,
        supersedes, hasFailureMode, usesPart
Action: createChangeOrder, approveDrawing, releasePart, scheduleMaintenance
```

Known-hard problems (these are the research surface, not implementation details):

- Cross-system identity — the same part carries different IDs in ERP/PLM/CAD/MES
- Unit/meaning drift, classification-system divergence
- Version/revision/effectivity semantics
- Export control and permissioning
- Geometric semantics (what a "feature" is, assembly context)
- Action invariants (what must hold when an approval executes)

Standards substrate (mature, use before inventing): STEP AP242, ISO 23247
(digital twin), OPC UA/AAS, MBSE/SysML, PROV-O, GD&T (ASME Y14.5 / ISO 1101).
CAD ML literature for geometry understanding: SketchGraphs, Fusion 360 Gallery,
DeepCAD, BrepGen. CAD semantic enrichment: Nzetchou et al. 2022; PLM
interoperability: McKenzie-Veal et al.

## Palantir primary sources (patents, not papers — Palantir publishes neither)

| Source | Content |
|---|---|
| US12405983B1 | LLM trained/fine-tuned to translate natural-language queries into ontology graph queries; retrieves metadata + data, can update the ontology — the agent-uses-ontology patent |
| US7962495B2 | Dynamic ontology data-store creation — the foundational ontology patent |
| US10268735B1 | Graph-based entity resolution across data sources |
| Palantir blog/docs | Ontology overview (object/property/link + action/function/interface/dynamic security); Action Types as single-transaction mutations; entity resolution at millions-of-records scale; "Connecting Agents to Decisions"; AutoResearch and the Fine-Tuning Ontology (December 2026) |

## ASML-lineage ML/DL literature — physics-plus-ML, not pure ML

ASML Research is explicit: most researchers hold PhDs in physics, optics,
mechatronics, or mathematics — ML is embedded in physical problem structure.
Curated papers, ordered for reading:

1. Yu Cao (ASML-Brion), *Machine Learning in Computational Lithography*, SPIE 2019 —
   OPC accuracy 2× improvement, deep-learning inverse models accelerating full-chip
   OPC, DL-SRAF improving DRAM contact-hole DoF by 24%, context-aware overlay control.
   The survey of what production ML-in-lithography actually looks like.
2. Schmitt-Weaver & Bhattacharyya, *Virtual overlay metrology for fault detection
   supported with integrated metrology and machine learning*, Proc. SPIE 9424 (2015) —
   NARX neural networks predicting overlay from alignment metrology, Bayesian
   regularization. The virtual-metrology template: infer expensive measurements
   from cheap ones.
3. H. Yang et al., *Imbalance-aware lithography hotspot detection: a deep learning
   approach*, JM3 2017 — plus the feature-tensor follow-ups (IEEE TCAD 2019) and
   arXiv 1807.06446 (ASML Brion authors). Detection under class imbalance — directly
   relevant to rare-failure-mode detection in any equipment domain.
4. C.I. Wei et al., *Machine learning enhanced OPC modeling for High-NA EUV*,
   SPIE 13980-30 (2026) — the current generation: ML inside High-NA OPC models.
5. ASML Prima Vera project materials (2023) — data+physics hybrid diagnostics moving
   lithography equipment toward predictive maintenance; the equipment-operations
   counterpart of the metrology line.

Adjacent active themes from the public research record: neural surrogates for
nonlinear wafer thermal/mechanical deformation (replacing FEM with
domain-decomposition neural nets for real-time prediction), learning-based
feedforward control for planar-motor wafer stages (residual-dynamics learning on
top of physics models), ML contamination estimation on optical calibration plates,
reinforcement-learning tooling for supply-chain optimization (TU/e collaboration).

**Design consequence for LISA's semiconductor wedge:** the oracle substrate for
this domain is virtual-metrology-shaped — cheap sensor/operational data predicting
expensive ground truth, with the error margins machine-checked. Physics-ML hybrid
models are the prediction layer; oracle verification is the evidence layer on top.

## Hiring-profile notes (for reference, not implementation)

The realistic team shape for ontology-mediated industrial agents per the Palantir
pattern: one PhD-level researcher (KR/ontology, data integration, CAD/PLM+ML, or
agent evaluation) + one forward-deployed engineer + one domain expert. PhD-only
teams write papers; the triad ships product. ASML-side public profiles of the
relevant type: computational-lithography ML researchers (Yu Cao, Chrysostomos
Batistakis), virtual-metrology scientists (Emil Schmitt-Weaver), diagnostics
data-science leadership (Jacek Kustra), distributed/federated optimization
researchers (Timo Deist). These are the competence archetypes, not a contact list.

## What LISA builds from this

- **Ontology-as-tools is the agent contract.** The MCP server already exposes
  verification as typed tools; the ontology wedge extends the same contract to
  industrial objects/actions — one tools paradigm, end to end.
- **Evaluation-before-fine-tuning is already the architecture.** Golden-question
  regression sets map onto golden-dataset benchmarks; pass^k gates decide when
  query-generation quality justifies post-training.
- **The semiconductor virtual-metrology wedge is the concrete oracle shape** —
  cheap operational data predicting expensive measurements, verified against
  measured references with stated tolerances. This is the FieldCraft rule applied
  to equipment data.

## Authorization and access design for agent platforms

Permission design is not a feature layered onto agent platforms — it is the control
structure that makes enterprise agents deployable at all. Design principle:
**permissions must be structural, not prompt-level.** A system-prompt instruction
("do not access X") is a suggestion the model can violate under pressure, injection,
or long-context degradation; enforcement at the tool/data layer is an actual boundary.

### The four enforcement points

| Point | Design | Failure it prevents |
|---|---|---|
| **Tool surface scoping** | Each agent role receives only the typed tools its operation class requires — read tools, propose tools, execute tools are separate grants. Skill/tool scoping follows the agentskills-style lifecycle: global (platform-wide), project/domain, session/task — narrower scope always wins on conflict | An exploration-phase agent mutating state; a solver invoking verifier-grade tools |
| **Data access design** | Object-level and attribute-level permissions in the ontology layer — the same security policy governs objects, links, actions, and memory. Retrieval is permission-aware server-side; clients never supply their own filters (same tenant-isolation rule as multi-tenant RAG) | Cross-tenant leakage; export-controlled or customer-confidential data reaching unauthorized sessions |
| **Action gating** | Write actions execute only through validated action types: schema validation, invariant checks, lifecycle-state preconditions, optional human approval for high-consequence classes. Actions stage as scenarios before writeback | PLM-state corruption: revision/lifecycle violations, unapproved change propagation |
| **Process/execution scoping** | The harness itself runs with least privilege — filesystem jails, network policy, no ambient credentials. Provider/solver code is untrusted by default | In-process malicious or broken code reaching production systems |

### Why this is a research area, not just engineering

1. **Verifiability of permission semantics** — permission policies and action
   invariants are themselves machine-checkable specifications. The oracle discipline
   applies: invariant violations in action traces are detectable, evidence-producing
   events. This is the concrete shape of "verification decides which autonomy
   classes are safe to train" (R5).
2. **Permission-aware training data** — traces captured for post-training must carry
   the permission context they were produced under, or the trained model learns
   behavior valid only for over-privileged sessions. Verifier-filtered datasets
   need permission metadata as a first-class column.
3. **Skill surface consistency** — as skill libraries grow (Voyager-style),
   contradicting skill preconditions/permissions silently corrupt each other.
   Consistency validation of skill surfaces against the permission model is an
   open problem with direct production consequences (the PLM work-logic failure
   mode).
4. **Substrate alignment** — ReBAC/policy engines (OpenFGA/OPA-class), dynamic
   security in the ontology layer, and ABAC over object attributes are mature
   substrates; the research question is their composition with agent tool surfaces
   and evidence, not their reinvention.
