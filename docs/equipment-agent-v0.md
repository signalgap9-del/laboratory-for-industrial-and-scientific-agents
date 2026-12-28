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
perceive (typed read tools)  →  reason (provider)  →  ProviderDecision
                                                           │
             well-formed ActionProposal  →  validate in code  →  execute / reject / stage
             parse failure               →  rejected outcome, registry bypassed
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
  measure of model intelligence (repo invariant). Issue #94 adds
  `OpenAICompatibleEquipmentProvider` for caller-configured
  OpenAI-compatible endpoints.

## LLM provider adapter

`OpenAICompatibleEquipmentProvider` sends one chat-completions request per
turn. The system message describes the equipment-operations role, the action
types with required arguments and approval classes, and the strict output
contract. The user message is the complete perception packet serialized as
compact JSON. The adapter requests one JSON object of the form
`{"proposals": [...]}` and requires every proposal item to carry exactly
`action_type`, `target_path`, `args`, and a non-empty `rationale` string.

Parsing is a boundary gate, not execution evidence. A top-level contract
failure invalidates the response. Within a valid top-level list, malformed
items become item-level parse failures while valid sibling items continue to
normal registry validation. Parse failures enter the run record as outcomes
with status `rejected`, reason `llm_output_parse_failure`, detail, and raw
model output. They never call `ActionRegistry.execute()`. Well-formed but
impossible actions still reach the registry, where the envelope, state,
schema, and approval checks reject or stage them. This separation keeps
output-format validation and equipment-authority validation independent.

The adapter returns `ProviderDecision`, one immutable object containing
well-formed proposals, parse failures, and optional telemetry. This shape was
chosen over mutable side-channel state because the run loop can merge one
explicit result without learning LLM concepts. Plain proposal lists remain
accepted for simple offline providers that have no parse failures or
telemetry.

`AgentRunRecord` now carries measurement counts:

- `proposals_total`: well-formed proposals plus parse rejection records. A
  top-level malformed response counts as one record.
- `proposals_parse_rejected`: outputs rejected at the provider output boundary.
- `proposals_executed`, `proposals_rejected`, `proposals_staged`: registry
  outcomes for well-formed proposals.

When the provider response reports them, the record also carries
`prompt_tokens`, `completion_tokens`, and `latency_s`. The keys are absent
from JSON evidence when the response does not report values. Token usage
uses the OpenAI-compatible `usage` object. Latency uses a top-level
`latency_s` value supplied by the transport; the stdlib HTTP transport adds
its measured round-trip latency there.

Network access is explicit. The default constructor path requires a caller
supplied `base_url` and optional `api_key`, and tests inject transport
objects. A configured endpoint receives the full perception packet. Do not
send customer data or secrets to an endpoint without authorization.
`RecordedTransport` replays fixture responses by canonical request
hash with no network access. Canonical hashing rounds floats to six decimal
places so small platform differences in floating-point libraries do not break
offline replay. The frozen fixtures in `fixtures/equipment-llm/` cover valid
in-envelope proposals, schema-violating output, and a well-formed envelope
violation. They are synthetic and hand-authored for the deterministic
wet-bench scenario.

## Formal envelope gate (#98)

Range checks are the floor, not the ceiling. `lisa.equipment.envelope` adds a
formal specification layer validated after the action-type preconditions
pass, for any action flagged `mutates_setpoint`:

- **Coupled constraints** — linear arithmetic across parameters
  (`sum(coeff_i * var_i) <op> bound`), expressing process-window
  intersections that no set of independent ranges can capture. The demo's
  violation case: 76C passes [20, 85] but violates the temperature-vs-
  concentration coupling and is rejected.
- **State-dependent activation** — constraints conditioned on the E10
  equipment state (e.g. a tighter ceiling while PRODUCTIVE, inactive in
  ENGINEERING).
- **Temporal constraints** — cooldown/sequencing arithmetic over derived
  variables (`_since_last_adjust_s::`), evaluated through the same kernel.
- **Provenance** — every constraint carries a machine-readable origin
  (manual / mined-from-history / engineer-declared). The spec-vs-implementation
  gap is the known failure mode of applied formal verification: a wrong spec
  proves the wrong thing, so where each constraint came from is first-class.
- **Proof kernel** — z3 (optional `smt` extra) checks the post-action
  assignment; unsat-core attribution names exactly the violated constraint
  set. At validation time every variable is constant, so the solver is a
  proof-carrying kernel rather than a search — the pure-python fallback
  evaluates identical arithmetic and the backends are cross-checked for
  agreement on a test matrix. `backend="strict"` fails closed when no solver
  is available; unevaluated constraints (unbound telemetry) reject rather
  than pass — a spec that cannot be evaluated is not a spec.

Verdicts serialize into the run record's outcome evidence. Rejection reasons
name the violated constraints and the solver that proved them.

## v0 action types

| Action | Approval | Preconditions checked in code |
|---|---|---|
| `adjust_setpoint` | AUTO | parameter exists, writable, numeric value inside envelope, equipment not down, formal envelope gate satisfied |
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

Golden-scenario evaluation harness with verdicts (#95); multi-agent ensemble
(#39); PHM-2018 real-trace adapter; SECS/GEM transport adapter (`secsgem`,
LGPL-flagged); scenario staging for approval-required actions. Envelope
follow-ons beyond the #98 slice: nonlinear constraint fragments where the
physics demands them, soft-constraint margins for advisory output, and
mined-from-history constraint extraction feeding provenance-tracked
proposals back into the spec.
