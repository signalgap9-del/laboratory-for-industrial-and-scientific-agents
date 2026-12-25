# OpenHAL and the open-source hardware-agent ecosystem — analysis

Status: analysis v1, 2026-12-25. What the open-source ecosystem around agent-operated hardware verifiably looks like, with OpenHAL as the closest developed analog to the MHS driver concept. License audits included per program rules. Companion: [model-hardware-standard.md](model-hardware-standard.md), [why-agents-operate-equipment.md](why-agents-operate-equipment.md).

## 1. Landscape verified 2026-12-25

Five independent open-source projects converge on the MHS shape before the MHS specification itself is even public:

| project | license | layer | core mechanism |
|---|---|---|---|
| OpenHAL (sohan-bhat) | Apache-2.0 | universal driver spec | `.hal.yaml` device files declaring channels/actions with units and limits; safety kernel checks range/rate/interlocks/confirmation |
| OpenMHP (kushalsinha) | open protocol | session/job layer | lease → durable job → pushed telemetry → release; survives agent departure; bridges OPC UA, ROS 2, SiLA 2, MQTT |
| model-hardware-protocol (Cuntinum) | Apache-2.0 | driver primitives | four primitives (READ/WRITE/EXECUTE/DISCOVER); three-tier safety (hard/soft/human gates); MCP-native |
| SINT (sint-ai) | open protocol + TS stack | enforcement/governance | capability tokens, T0-T3 approval tiers, physical-constraint enforcement, tamper-evident evidence log — a gate in front of MCP/OPC UA/ROS/MAVLink, not a driver |
| IndustriAgents/OPCUA-MCP | open | connectivity bridge | OPC UA ↔ MCP bridge; read-only by default; control only on allowlisted targets within set limits, audit-logged |

The convergence itself is the fact with the most information in it: multiple independent authors, before any standard is public, built the same shape — device-declared limits, safety enforced outside the model, audit trails, MCP as the agent-facing surface. The interface layer is commoditizing in real time.

## 2. OpenHAL — the closest look

Verified facts (repository, 2026-12-25): Apache-2.0; solo-author project with high commit volume; 36 drivers; specification directory, device-file library, core runtime, Arduino firmware path, dashboard; documentation site. Design points from its documentation:

- **Device files as the unit of truth.** A `.hal.yaml` file lists a device's channels and actions with units and limits — functionally the same concept as the MHS reference file: the machine description the agent never has to discover by trial.
- **Safety kernel outside the model.** Range, rate, interlocks, and confirmation checks run before any driver acts; out-of-envelope commands fail closed (`LIMIT_EXCEEDED`).
- **Risk-tiered human gates.** Channels carry risk levels; high-risk channels stay read-only until a person confirms limits — and the documentation states explicitly that **an agent's proposal never counts as confirmation**. Only a person lowers a risk level. Each hardware-changing command needs a single-use grant for that exact command.
- **Stale-input denial.** A stale or missing sensor reading blocks commands — fail-closed on data quality, a real-world lesson most agent frameworks never learn.
- **Hash-chained audit log.** Every decision is recorded in a tamper-evident chain.
- **Honest conformance posture.** All 36 drivers pass a conformance suite — on simulators. The author states none is verified on real hardware yet. This is the correct epistemic posture and also the ecosystem's visible gap.

## 3. What the ecosystem validates and what it leaves open

### Validated

- **The envelope belongs to the device, not the model.** Every project independently implements limits as declared data enforced outside the agent — the safety-as-architecture thesis is now consensus design, not a position this program has to argue.
- **Human confirmation must be non-delegable.** OpenHAL's rule that an agent proposal never constitutes confirmation is exactly right and worth adopting verbatim as a principle: approval authority cannot flow through the system being approved.
- **Fail-closed on data quality.** Stale readings blocking commands is the kind of rule that only comes from thinking about real failure modes; adopt it for any equipment-facing runtime.

### The open gap — this program's layer, measured against reality

None of the five projects verifies correctness of outcomes. They enforce envelopes — commands stay inside declared limits — and they log evidence of what was commanded. What none of them does is determine whether the commanded action achieved the intended physical result, nor whether the device file itself describes the machine correctly. OpenHAL's own conformance posture makes the gap concrete: the drivers conform to the specification on simulators, but conformance to a spec is not correspondence with a machine. Three distinct questions are visible now:

1. Did the command stay inside the envelope? — solved shape, commoditizing.
2. Did the device file / tags / metadata describe the machine correctly? — unsolved everywhere, including MHS (the tag-provenance problem).
3. Did the action produce the intended physical outcome? — unsolved everywhere.

Question 1 is the interface layer's business. Questions 2 and 3 are oracle business. The ecosystem's existence strengthens rather than threatens this program's position: the interface layer commoditizing means the differentiation moves to the verification layer, which remains unoccupied.

## 4. Positions adopted

- **License audit:** all five projects carry permissive open licenses (Apache-2.0 confirmed for OpenHAL and MHP); reading their designs is clean. Per program rules, implementations here re-implement from documented design, not copied code.
- **Do not build a competing driver layer.** The commodity direction is clear; adopting an existing interface layer (or the MHS spec when public) beats authoring a sixth.
- **Adopt as design inputs:** non-delegable human confirmation, single-use grants for hardware-changing commands, stale-input denial, hash-chained audit — all four are cheap, correct, and compatible with the evidence format.
- **Research-backlog candidate:** an oracle-for-device-files experiment — given a `.hal.yaml`-style declaration and a simulated device with known truth, can a verifier detect declaration/reality mismatches? This is question 2 made concrete and is within reach of the existing fixture infrastructure.
