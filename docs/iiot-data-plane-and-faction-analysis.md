# IIoT data plane and the orchestration-vs-embodiment split — analysis

Status: analysis v1, 2026-12-25. Two connected analyses: (1) the industrial connectivity layer map — the protocols that actually move equipment data, and where an equipment-connectivity company sits in the stack; (2) the orchestration-vs-embodiment bifurcation of frontier AI and what it means for the equipment layer. Domain-standard knowledge is stated as such; dated external claims carry their sources.

## Part 1 — The IIoT data plane: what actually moves equipment data

### 1.1 The layer map

Industrial data movement is not one protocol but a stack of non-competing layers, each solving a different problem:

| layer | protocol family | what it actually does |
|---|---|---|
| device/equipment-native | SECS/GEM (SEMI E4 HSMS, E5 SECS-II, E30 GEM, E37 HSMS-SS) | semiconductor equipment's native event/alarm/variable reporting and remote command interface — host asks, equipment answers, equipment raises events |
| device/equipment-native, next gen | SEMI EDA / Interface A (E120 CEM, E125, E128, E134, E164 EDA Common Metadata) | self-describing equipment metadata + high-rate structured data collection — the equipment publishes its own model, consumers subscribe |
| industrial control/measurement | OPC UA (IEC 62541) | secure, typed, object-oriented industrial data exchange — client-server plus PubSub; the general-industry self-describing substrate, with companion specifications per vertical |
| lightweight telemetry transport | MQTT + Sparkplug B | publish-subscribe transport for constrained networks; Sparkplug B adds topic namespace, payload typing, birth/death certificates — the transport, not the semantics |
| execution/operations | MES (ISA-95 Level 3) | consumes the above: work orders, genealogy, recipes, WIP tracking — a *consumer* of the data plane, not part of it |
| enterprise | ERP (ISA-95 Level 4) | orders, inventory, finance — another consumer, further up |

Two structural facts follow. First, **OPC UA and SECS/GEM are not competitors** — they are domain substrates for general industry and semiconductor equipment respectively; a semiconductor data platform treats SECS/GEM/EDA as the equipment-native truth and uses OPC UA where the general-industrial world (PLC lines, facilities, non-semiconductor equipment) lives. Second, **MQTT/Sparkplug is a transport, not a data model** — it moves bytes; the semantics still come from the layer above. Treating MQTT as a data architecture is a category error that recurs constantly in industry marketing.

### 1.2 Where the connectivity company sits — and why it is the leverage point

The equipment-connectivity business (PLC/equipment connection, data collection, normalization) is the layer that turns four incompatible native dialects into one consumable stream. It is unglamorous and structurally decisive:

- **Everything above is a consumer.** MES, ERP, quality systems, predictive maintenance, any AI — all of them are downstream consumers whose correctness is bounded by the fidelity of this layer. Semantic loss here (units dropped, sampling aliased, timestamps unsynchronized, equipment states misinterpreted) propagates upward undetectably. No downstream intelligence can recover information the collection layer destroyed.
- **The standards-first position is validated by the shape of the standards themselves.** EDA's self-describing metadata and OPC UA's address-space model both encode the same lesson: machine-readable self-description is what makes a data plane consumable by arbitrary consumers — including future consumers like agents — rather than by one bespoke integration at a time.
- **The MES relationship is producer-consumer, not overlap.** A connectivity/data-platform company does not compete with MES; it feeds it. The practical consequence for anyone working at the equipment layer: the interfaces that matter are the equipment-native ones (SECS/GEM/EDA in semiconductor) and the collection semantics (what exactly was sampled, at what rate, with what clock), not the MES's internal workflow models.

### 1.3 Where agents enter this stack — and the constraint nobody can repeal

The MHS/open-hardware-agent ecosystem plugs in *above* this data plane, not instead of it: agents consume what the connectivity layer exposes and issue writes through whatever control paths exist below. The data plane remains the equipment-native substrate; the agent interface is a shim over it. This is the same position taken in the MHS analysis for SECS/GEM, generalized: **interface standards specify how actions are written; the data plane determines what is knowable; neither determines whether actions were correct.**

## Part 2 — Orchestration vs embodiment: the bifurcation, dated

### 2.1 The split as verified (2026-12)

ABI Research analysis (2026) names the bifurcation directly. **Embodiment camp** — Google DeepMind, Meta, Physical Intelligence: invest in robotics-specific foundation models and VLA architectures, learning the control policy end-to-end (Meta's VL-JEPA family among them). **Orchestration camp** — Anthropic, OpenAI, Microsoft/AWS, increasingly xAI: frontier reasoning models do not become robot brains; they program, coordinate, and manage robotic systems through interface layers — Anthropic's MHS and emerging physical-AI toolchains from the cloud providers are this camp's artifacts. OpenAI, notably, straddles: publicly in the orchestration frame (Altman's 2026 "Gentle Singularity" roadmap places real-world robots around 2027 as a downstream of cognitive capability), while simultaneously building a quiet humanoid lab — reportedly ~100 data collectors, household-task manipulation — whose purpose looks less like a product than like industrialized generation of physical-interaction training data (Business Insider, 2026-01; hiring-pattern analysis, mid-2026).

### 2.2 The strongest case for each camp — stated fairly

**For orchestration:** (1) Factories and labs are already full of purpose-built machines that outperform any generalist body at their task; the bottleneck was never motion but integration, and integration is a reasoning problem. (2) The Chinese dark-factory evidence (2026-12-25 analysis): production runs on deterministic automation with classical ML in advisory roles — orchestration is not a bet on the future but a description of the working present. (3) Liability and safety: keeping the probabilistic system out of the real-time loop is the only architecture regulators and insurers can certify today. (4) Capital efficiency: orchestration rides existing installed equipment instead of requiring new bodies.

**For embodiment:** (1) The automated fraction is the easy fraction — the unautomated tail (changeovers, cable/harness handling, deformables, exception recovery, unstructured environments) is exactly what fixed automation cannot close, and that tail is where labor cost concentrates in high-mix economies. (2) Data flywheel: physical interaction data is the scarcest training resource in AI; whoever owns the bodies owns the data-generating apparatus — this is the logic of OpenAI's data-collection lab, not a contradiction of it. (3) Generality compounds: a fixed automation line is worthless when the product changes; a generalist policy amortizes across tasks. (4) The historical precedent: every previous general-purpose technology looked uneconomic against dedicated machinery in its first decade.

### 2.3 The resolution this program adopts

The two camps are not answering the same question. Orchestration answers "how does AI create value over the equipment that exists" — and the evidence says it does so now, through exactly the layered structure this program documents: agents reason, deterministic systems execute, humans take exceptions, independent verification gates everything. Embodiment answers "how does AI close the unstructured tail" — a real question with no public verified answer yet (the INTACT-Zero episode: claims without artifacts; R2S2R: learned policies not yet beating agent-written control out of distribution).

For the equipment-operations domain specifically the question is not close. Semiconductor equipment is the most instrumented, most standardized, most envelope-constrained environment in industry; its unstructured tail is small and its cost of incorrect action is extreme. Orchestration with verification is the only viable shape here for the foreseeable horizon — while the honest observer note remains that embodiment progress should be tracked, because if the tail ever closes, it closes first in exactly the high-value manufacturing environments where this program works.

## 3. Positions adopted

- **IIoT study axis confirmed:** the data plane — OPC UA / MQTT-Sparkplug / SECS-GEM / EDA as complementary layers — is the correct frame; MES/ERP are consumers, not the subject.
- **Collection fidelity as first-class correctness target:** semantic loss at the connectivity layer is undetectable upstream — this belongs in the program's threat model for any equipment-AI evaluation.
- **Faction position:** orchestration-plus-verification for equipment domains, stated as evidence-based position rather than ideology; embodiment tracked as a monitored variable, not dismissed.
