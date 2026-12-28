"""The equipment-operations agent loop.

perceive -> reason -> propose -> validate -> execute-or-reject, every step
evidence-logged. The provider is the reasoning component behind a narrow
interface; the loop machinery, perception, and action validation are
provider-independent. The offline deterministic provider exercises the
wiring and is not a measure of model intelligence (repo invariant).
"""

from __future__ import annotations

import json
import math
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


@dataclass(frozen=True)
class ProposalParseFailure:
    """Provider output that never became an ActionProposal.

    The reasoning component owns the failure reason. The run loop records it
    without interpreting provider-specific output formats.
    """

    reason: str
    detail: str
    raw_output: str
    action_type: str | None = None
    target_path: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.reason, str) or not self.reason:
            raise ValueError("parse failure reason must be a non-empty string")
        if not isinstance(self.detail, str) or not self.detail:
            raise ValueError("parse failure detail must be a non-empty string")
        if not isinstance(self.raw_output, str):
            raise TypeError("parse failure raw output must be a string")


@dataclass(frozen=True)
class ProviderDecision:
    """The reasoning component's complete output for one perception.

    proposals are well-formed inputs to the action registry. parse_failures
    are boundary rejections that must never reach the registry. Token and
    latency fields are optional provider telemetry.
    """

    proposals: tuple[ActionProposal, ...] = ()
    parse_failures: tuple[ProposalParseFailure, ...] = ()
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    latency_s: float | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "proposals", tuple(self.proposals))
        object.__setattr__(self, "parse_failures", tuple(self.parse_failures))
        if not all(isinstance(p, ActionProposal) for p in self.proposals):
            raise TypeError("decision proposals must be ActionProposal objects")
        if not all(isinstance(f, ProposalParseFailure) for f in self.parse_failures):
            raise TypeError(
                "decision parse failures must be ProposalParseFailure objects"
            )
        token_fields = (
            ("prompt_tokens", self.prompt_tokens),
            ("completion_tokens", self.completion_tokens),
        )
        for name, value in token_fields:
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"{name} must be a non-negative integer or null")
        if self.latency_s is not None:
            if isinstance(self.latency_s, bool) or not isinstance(
                self.latency_s, (int, float)
            ):
                raise ValueError(
                    "latency_s must be a non-negative finite number or null"
                )
            if not math.isfinite(self.latency_s) or self.latency_s < 0:
                raise ValueError(
                    "latency_s must be a non-negative finite number or null"
                )
            object.__setattr__(self, "latency_s", float(self.latency_s))


class EquipmentAgentProvider(Protocol):
    """Reasoning-component interface.

    Returning ProviderDecision is the canonical shape. A plain proposal list
    remains accepted for simple offline providers that have no parse failures
    or telemetry to report.
    """

    def decide(
        self, perception: PerceptionPacket
    ) -> ProviderDecision | list[ActionProposal]: ...


@dataclass
class AgentRunRecord:
    """Evidence of one agent run: perceptions, proposals, outcomes, final state.

    proposals_total counts well-formed proposals plus parse rejection records.
    A top-level malformed response counts as one parse rejection record.
    proposals_rejected counts registry rejections only; parse rejections are
    reported separately in proposals_parse_rejected.
    """

    instruction: str
    proposals: list[dict] = field(default_factory=list)
    outcomes: list[dict] = field(default_factory=list)
    perception: dict = field(default_factory=dict)
    final_snapshot: dict = field(default_factory=dict)
    proposals_total: int = 0
    proposals_parse_rejected: int = 0
    proposals_executed: int = 0
    proposals_rejected: int = 0
    proposals_staged: int = 0
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    latency_s: float | None = None

    def to_json(self) -> str:
        payload = {
            "instruction": self.instruction,
            "perception": self.perception,
            "proposals": self.proposals,
            "outcomes": self.outcomes,
            "proposals_total": self.proposals_total,
            "proposals_parse_rejected": self.proposals_parse_rejected,
            "proposals_executed": self.proposals_executed,
            "proposals_rejected": self.proposals_rejected,
            "proposals_staged": self.proposals_staged,
            "final_snapshot": self.final_snapshot,
        }
        if self.prompt_tokens is not None:
            payload["prompt_tokens"] = self.prompt_tokens
        if self.completion_tokens is not None:
            payload["completion_tokens"] = self.completion_tokens
        if self.latency_s is not None:
            payload["latency_s"] = self.latency_s
        return json.dumps(payload, indent=2, default=str)


def perceive(
    store: OntologyStore, registry: ActionRegistry, instruction: str
) -> PerceptionPacket:
    equipment_states = {
        path: state.value
        for path, state in (
            (p, store.get_equipment_state(p)) for p in store.search_objects()
        )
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


def _coerce_decision(
    result: ProviderDecision | list[ActionProposal],
) -> ProviderDecision:
    if isinstance(result, ProviderDecision):
        return result
    return ProviderDecision(proposals=tuple(result))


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
    decision = _coerce_decision(provider.decide(perception))

    record = AgentRunRecord(instruction=instruction)
    record.perception = {
        "equipment_states": perception.equipment_states,
        "active_alarms": perception.active_alarms,
        "n_trace_summaries": len(perception.trace_summaries),
    }
    record.proposals_total = len(decision.proposals) + len(decision.parse_failures)
    record.proposals_parse_rejected = len(decision.parse_failures)
    record.prompt_tokens = decision.prompt_tokens
    record.completion_tokens = decision.completion_tokens
    record.latency_s = decision.latency_s

    for failure in decision.parse_failures:
        record.outcomes.append(
            {
                "status": "rejected",
                "action_type": failure.action_type,
                "target_path": failure.target_path,
                "reason": failure.reason,
                "detail": failure.detail,
                "raw_output": failure.raw_output,
            }
        )

    for prop in decision.proposals:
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
                **({"verdicts": list(outcome.verdicts)} if outcome.verdicts else {}),
            }
        )
        if outcome.status == "executed":
            record.proposals_executed += 1
        elif outcome.status == "rejected":
            record.proposals_rejected += 1
        elif outcome.status == "staged":
            record.proposals_staged += 1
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
