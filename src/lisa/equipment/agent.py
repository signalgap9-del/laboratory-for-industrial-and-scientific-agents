"""The equipment-operations agent loop.

perceive -> reason -> propose -> validate -> execute-or-reject, every step
evidence-logged. The provider is the reasoning component behind a narrow
interface; the loop machinery, perception, and action validation are
provider-independent. The offline deterministic provider exercises the
wiring and is not a measure of model intelligence (repo invariant).
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Protocol

from .actions import ActionProposal, ActionRegistry
from .store import OntologyStore


@dataclass(frozen=True)
class PerceptionPacket:
    """Everything the reasoning component may see on one turn."""

    instruction: str
    equipment_states: dict[str, str]
    active_alarms: list[dict]
    trace_summaries: list[dict]
    available_actions: list[dict]


class EquipmentAgentProvider(Protocol):
    """Reasoning-component interface. Implementations: offline deterministic
    double (tests), LLM adapters (follow-on)."""

    def decide(self, perception: PerceptionPacket) -> list[ActionProposal]:
        ...


@dataclass
class AgentRunRecord:
    """Evidence of one agent run: perceptions, proposals, outcomes, final state."""

    instruction: str
    proposals: list[dict] = field(default_factory=list)
    outcomes: list[dict] = field(default_factory=list)
    perception: dict = field(default_factory=dict)
    final_snapshot: dict = field(default_factory=dict)

    def to_json(self) -> str:
        return json.dumps(
            {
                "instruction": self.instruction,
                "perception": self.perception,
                "proposals": self.proposals,
                "outcomes": self.outcomes,
                "final_snapshot": self.final_snapshot,
            },
            indent=2,
            default=str,
        )


def perceive(store: OntologyStore, registry: ActionRegistry, instruction: str) -> PerceptionPacket:
    equipment_states = {
        path: state.value
        for path, state in ((p, store.get_equipment_state(p)) for p in store.search_objects())
        if state is not None
    }
    trace_summaries = []
    for path in store.search_objects():
        obj = store.get_object(path)
        if obj is None:
            continue
        for p in obj["parameters"]:
            if p["writable"]:
                continue
            summary = store.get_trace_window(path, p["name"])
            if summary is not None:
                trace_summaries.append(
                    {
                        "equipment_path": path,
                        "parameter": p["name"],
                        "unit": summary["unit"],
                        "statistics": summary["statistics"],
                        "process": summary["process"],
                    }
                )
    return PerceptionPacket(
        instruction=instruction,
        equipment_states=equipment_states,
        active_alarms=store.list_alarms(active_only=True),
        trace_summaries=trace_summaries,
        available_actions=registry.describe(),
    )


def run_agent_loop(
    store: OntologyStore,
    provider: EquipmentAgentProvider,
    instruction: str,
    *,
    registry: ActionRegistry | None = None,
    at_s: float | None = None,
) -> AgentRunRecord:
    """One perceive-reason-validate-act turn. Returns the full evidence record."""
    reg = registry or ActionRegistry()
    at = time.time() if at_s is None else at_s
    perception = perceive(store, reg, instruction)
    proposals = provider.decide(perception)

    record = AgentRunRecord(instruction=instruction)
    record.perception = {
        "equipment_states": perception.equipment_states,
        "active_alarms": perception.active_alarms,
        "n_trace_summaries": len(perception.trace_summaries),
    }
    for prop in proposals:
        outcome = reg.execute(store, prop, at_s=at)
        record.proposals.append(
            {
                "action_type": prop.action_type,
                "target_path": prop.target_path,
                "args": prop.args,
                "rationale": prop.rationale,
            }
        )
        record.outcomes.append(
            {
                "status": outcome.status,
                "action_type": outcome.action_type,
                "target_path": outcome.target_path,
                "reason": outcome.reason,
            }
        )
    record.final_snapshot = store.snapshot()
    return record


class DeterministicOpsProvider:
    """Offline rule-based reasoning double for regression tests.

    Implements the reference operations policy a process engineer would
    apply: acknowledge active alarms, then counteract statistically
    significant parameter drift with in-envelope setpoint corrections.
    Deterministic; measures nothing about LLM capability.
    """

    def decide(self, perception: PerceptionPacket) -> list[ActionProposal]:
        proposals: list[ActionProposal] = []
        for alarm in perception.active_alarms:
            proposals.append(
                ActionProposal(
                    action_type="acknowledge_alarm",
                    target_path=alarm["equipment_path"],
                    args={"alarm_id": alarm["alarm_id"]},
                    rationale=f"acknowledge active alarm {alarm['code']}",
                )
            )
        for summary in perception.trace_summaries:
            stats = summary["statistics"]
            if stats.get("count", 0) < 30:
                continue
            drift = stats.get("drift", 0.0)
            mean = stats.get("mean", 0.0)
            if summary["parameter"] == "bath_temp_c" and abs(drift) > 1.0:
                correction = round(mean - 0.5 * drift, 2)
                proposals.append(
                    ActionProposal(
                        action_type="adjust_setpoint",
                        target_path=summary["equipment_path"],
                        args={"parameter": "bath_temp_setpoint_c", "value": correction},
                        rationale=f"bath temperature drifted {drift:+.2f} degC over window; counteract within envelope",
                    )
                )
        return proposals
