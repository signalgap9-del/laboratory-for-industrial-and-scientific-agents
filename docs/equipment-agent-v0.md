# Equipment-operations agent v0 — module documentation

Issue #92. First implementation of the design order in
[industrial-ontology-agent-design.md](industrial-ontology-agent-design.md):
ontology v1 → typed read tools → agent loop. Write actions are present from
the start because validation-in-code is the point of the architecture;
the approval-class ladder is the autonomy policy knob.

## What this is

`lisa.equipment` is the equipment-operations agent domain pack: an
E120-grounded equipment ontology, typed read tools, an action registry
whose preconditions are checked in code, and the
perceive→reason→propose→validate→act loop. It runs fully offline against a
deterministic synthetic wet-process bench.

## Standards basis

All object/state/context modeling implements the standards slice per
[semiconductor-equipment-standards.md](semiconductor-equipment-standards.md)
— nothing invented where standards speak:

| Concern | Standard | Implementation |
|---|---|---|
| Object hierarchy | SEMI E120 (CEM) | `EquipmentNode`: equipment→module→submodule paths |
| Equipment states | SEMI E10 (RAM) | `EquipmentState`: productive/standby/engineering/down×2/non-scheduled |
| Self description | SEMI E125 (EqSD) | `ParameterDef` + `self_describe()`: type, unit, rate, envelope |
| Process context | SEMI E40/E90 shape | `ProcessContext`: recipe/step/lot/wafer |
| Read/write separation | EDA vs SECS/GEM two-channel design | `OntologyStore` exposes no public mutation; writes only via `ActionRegistry` |

Precision schema rules (standards doc §8): unit and sampling rate are
mandatory parameter fields; context binding is enforced by construction —
a reading without equipment path/parameter/unit/timestamp is
unrepresentable; writable parameters must declare envelopes.

## Architecture

```
perceive (typed read tools)  →  reason (provider)  →  propose (ActionProposal)
                                                           │
                                    validate (code: schema, E10 state, envelope, approval class)
                                                           │
                                            execute / reject / stage — all logged
```

- **Read channel** — `OntologyStore` typed tools: `search_objects`,
  `get_object`, `traverse_links`, `get_trace_window`, `list_alarms`.
- **Write channel** — `ActionRegistry.execute()`: schema check → approval
  class gate → precondition validation → apply or reject. Rejections are
  first-class outcomes with machine-readable reasons.
- **Approval ladder** — `ApprovalClass.AUTO` (validated, applied),
  `APPROVAL_REQUIRED` (staged for human sign-off, state untouched),
  `MANUAL_ONLY` (never agent-executable). The class assignment is the
  policy knob: customer trust progression means reclassifying action
  types, not rebuilding the agent.
- **Reasoning** — `EquipmentAgentProvider` protocol. v0 ships
  `DeterministicOpsProvider`, an offline rule-based double implementing a
  reference operations policy. It exercises loop wiring and is not a
  measure of model intelligence (repo invariant). LLM adapters are a
  follow-on issue.

## v0 action types

| Action | Approval | Preconditions checked in code |
|---|---|---|
| `adjust_setpoint` | AUTO | parameter exists, writable, numeric value inside envelope, equipment not down |
| `acknowledge_alarm` | AUTO | alarm currently active |
| `transition_state` | APPROVAL_REQUIRED | target is equipment node, valid E10 state |
| `request_maintenance` | AUTO | target in ontology, notes present |

## Synthetic fixture

`build_store()` — single-wafer wet cleaning bench (chem bath + heater
submodule, rinse tank, dryer) matching the mid-tier Korean equipment-maker
domain. Three deterministic seeded scenarios: `normal`,
`heater_degradation` (control-effort climb + temperature drift + active
warning alarm), `concentration_decay`. Doubles as frozen-fixture source
for the evaluation harness follow-on.

## Follow-ons (not in v0)

LLM provider adapter over the same perception packet; golden-scenario
evaluation harness with verdicts; multi-agent ensemble (#39); PHM-2018
real-trace adapter; SECS/GEM transport adapter (`secsgem`, LGPL-flagged);
scenario staging for approval-required actions.
