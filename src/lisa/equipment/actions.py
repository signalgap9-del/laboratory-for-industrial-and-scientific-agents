"""Action registry — the ontology's verbs, Palantir Action-Type pattern.

Every action type declares its target, parameter schema, preconditions, and
approval class. execute_action validates schema, preconditions (E10 state
machine, parameter envelopes), and approval class before any mutation.
Rejections are first-class logged outcomes, not exceptions.

Write actions are the ONLY mutation path into the store — the structural
two-channel separation. Preconditions are checked in code, never in prompts.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum

from .ontology import EquipmentState, NodeType
from .store import OntologyStore


class ApprovalClass(Enum):
    """How much autonomy an action type carries. The policy knob lives here:
    reclassifying an action type changes gate strength without rebuilding
    anything — the ladder from supervised to autonomous operation."""

    AUTO = "auto"  # validated then executed immediately
    APPROVAL_REQUIRED = "approval_required"  # staged pending human sign-off
    MANUAL_ONLY = "manual_only"  # never agent-executable; advisory output only


@dataclass(frozen=True)
class ActionProposal:
    """An agent's structured proposal: action type, target, arguments, rationale."""

    action_type: str
    target_path: str
    args: dict
    rationale: str = ""


@dataclass(frozen=True)
class ActionOutcome:
    status: str  # "executed" | "rejected" | "staged"
    action_type: str
    target_path: str
    reason: str
    at_s: float


@dataclass(frozen=True)
class ActionType:
    name: str
    target_node_type: NodeType | None  # None = targets non-node entities (alarms)
    required_args: tuple[str, ...]
    approval: ApprovalClass
    validate: Callable[[OntologyStore, ActionProposal], str | None]  # None = pass, str = rejection reason


def _validate_adjust_setpoint(store: OntologyStore, prop: ActionProposal) -> str | None:
    obj = store.get_object(prop.target_path)
    if obj is None:
        return f"target {prop.target_path!r} not in ontology"
    params = {p["name"]: p for p in obj["parameters"]}
    param = prop.args.get("parameter")
    if param not in params:
        return f"parameter {param!r} not present on {prop.target_path!r}"
    spec = params[param]
    if not spec["writable"]:
        return f"parameter {param!r} is read-only telemetry"
    value = prop.args.get("value")
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return "value must be numeric"
    lo, hi = spec["envelope"]
    if not (lo <= float(value) <= hi):
        return f"value {value} outside envelope [{lo}, {hi}]"
    eqp = prop.target_path.split("/")[0]
    state = store.get_equipment_state(eqp)
    if state in (EquipmentState.UNSCHEDULED_DOWNTIME, EquipmentState.SCHEDULED_DOWNTIME):
        return f"equipment {eqp} is down ({state.value}); setpoint writes blocked"
    return None


def _validate_acknowledge_alarm(store: OntologyStore, prop: ActionProposal) -> str | None:
    alarm_id = prop.args.get("alarm_id")
    active = {a["alarm_id"] for a in store.list_alarms(active_only=True)}
    if alarm_id not in active:
        return f"alarm {alarm_id!r} not active"
    return None


def _validate_transition_state(store: OntologyStore, prop: ActionProposal) -> str | None:
    obj = store.get_object(prop.target_path)
    if obj is None or obj["node_type"] != NodeType.EQUIPMENT.value:
        return "target must be an equipment node"
    try:
        EquipmentState(prop.args.get("target_state", ""))
    except ValueError:
        return f"unknown E10 state {prop.args.get('target_state')!r}"
    return None


def _validate_request_maintenance(store: OntologyStore, prop: ActionProposal) -> str | None:
    obj = store.get_object(prop.target_path)
    if obj is None:
        return f"target {prop.target_path!r} not in ontology"
    if not prop.args.get("notes"):
        return "maintenance request requires notes"
    return None


DEFAULT_ACTION_TYPES: tuple[ActionType, ...] = (
    ActionType(
        name="adjust_setpoint",
        target_node_type=None,
        required_args=("parameter", "value"),
        approval=ApprovalClass.AUTO,
        validate=_validate_adjust_setpoint,
    ),
    ActionType(
        name="acknowledge_alarm",
        target_node_type=None,
        required_args=("alarm_id",),
        approval=ApprovalClass.AUTO,
        validate=_validate_acknowledge_alarm,
    ),
    ActionType(
        name="transition_state",
        target_node_type=NodeType.EQUIPMENT,
        required_args=("target_state",),
        approval=ApprovalClass.APPROVAL_REQUIRED,
        validate=_validate_transition_state,
    ),
    ActionType(
        name="request_maintenance",
        target_node_type=None,
        required_args=("notes",),
        approval=ApprovalClass.AUTO,
        validate=_validate_request_maintenance,
    ),
)


class ActionRegistry:
    """Validation and dispatch for ontology actions."""

    def __init__(self, action_types: tuple[ActionType, ...] = DEFAULT_ACTION_TYPES) -> None:
        self._types = {a.name: a for a in action_types}

    def describe(self) -> list[dict]:
        return [
            {
                "name": a.name,
                "required_args": list(a.required_args),
                "approval": a.approval.value,
            }
            for a in self._types.values()
        ]

    def execute(self, store: OntologyStore, prop: ActionProposal, at_s: float | None = None) -> ActionOutcome:
        at = time.time() if at_s is None else at_s
        atype = self._types.get(prop.action_type)
        if atype is None:
            return ActionOutcome("rejected", prop.action_type, prop.target_path, "unknown action type", at)
        missing = [k for k in atype.required_args if k not in prop.args]
        if missing:
            return ActionOutcome("rejected", prop.action_type, prop.target_path, f"missing args: {missing}", at)
        if atype.approval is ApprovalClass.MANUAL_ONLY:
            return ActionOutcome("rejected", prop.action_type, prop.target_path, "manual-only action class", at)
        reason = atype.validate(store, prop)
        if reason is not None:
            return ActionOutcome("rejected", prop.action_type, prop.target_path, reason, at)
        if atype.approval is ApprovalClass.APPROVAL_REQUIRED:
            return ActionOutcome("staged", prop.action_type, prop.target_path, "staged pending human approval", at)
        self._apply(store, prop, at)
        return ActionOutcome("executed", prop.action_type, prop.target_path, "validated and applied", at)

    def _apply(self, store: OntologyStore, prop: ActionProposal, at_s: float) -> None:
        if prop.action_type == "adjust_setpoint":
            store._apply_setpoint(prop.target_path, str(prop.args["parameter"]), float(prop.args["value"]), at_s)
        elif prop.action_type == "acknowledge_alarm":
            store._acknowledge_alarm(str(prop.args["alarm_id"]), at_s)
        elif prop.action_type == "request_maintenance":
            store._state.event_log.append(
                {
                    "kind": "maintenance_requested",
                    "path": prop.target_path,
                    "notes": prop.args["notes"],
                    "at_s": at_s,
                }
            )
        else:
            raise ValueError(f"no applier for {prop.action_type!r}")
