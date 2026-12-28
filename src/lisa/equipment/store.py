"""In-memory ontology store with typed read tools.

The store is the agent's world surface: E120 object tree, E10 equipment
states, active process context, and alarms. Read tools are the agent's
default channel. Writes happen ONLY through the action registry
(actions.py) — the two-channel separation the industry itself designed
(EDA for data, SECS/GEM for control) enforced structurally: this class
exposes no public mutation method for equipment parameters.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from .ontology import EquipmentNode, EquipmentState, NodeType
from .traces import ProcessContext, TraceWindow


@dataclass(frozen=True)
class Alarm:
    """An active equipment alarm/exception (E125 exception shape)."""

    alarm_id: str
    equipment_path: str
    code: str
    message: str
    raised_at_s: float
    acknowledged: bool = False


@dataclass
class _MutableState:
    """Internal operational state. Not part of the object schema — mutable
    by definition, mutated only by the store's own transition methods and
    the action registry."""

    equipment_states: dict[str, EquipmentState] = field(default_factory=dict)
    setpoints: dict[tuple[str, str], float] = field(default_factory=dict)
    active_process: ProcessContext | None = None
    alarms: dict[str, Alarm] = field(default_factory=dict)
    event_log: list[dict] = field(default_factory=list)


class OntologyStore:
    """The equipment ontology: immutable object tree + operational state."""

    def __init__(self) -> None:
        self._nodes: dict[str, EquipmentNode] = {}
        self._traces: dict[tuple[str, str], list[TraceWindow]] = {}
        self._state = _MutableState()

    # --- registration (authoring-time, not agent-facing) ---

    def register_node(self, node: EquipmentNode) -> None:
        if node.path in self._nodes:
            raise ValueError(f"duplicate node path {node.path!r}")
        parent = node.parent_path
        if parent is not None and parent not in self._nodes:
            raise ValueError(
                f"parent {parent!r} must be registered before {node.path!r}"
            )
        self._nodes[node.path] = node
        if parent is not None:
            p = self._nodes[parent]
            self._nodes[parent] = EquipmentNode(
                path=p.path,
                node_type=p.node_type,
                parameters=p.parameters,
                description=p.description,
                children=tuple(sorted(set(p.children) | {node.path})),
                envelope_constraints=p.envelope_constraints,
            )
        if node.node_type is NodeType.EQUIPMENT:
            self._state.equipment_states.setdefault(node.path, EquipmentState.STANDBY)

    def load_trace(self, window: TraceWindow) -> None:
        key = (window.equipment_path, window.parameter)
        self._traces.setdefault(key, []).append(window)

    # --- typed read tools (the agent's read channel) ---

    def search_objects(
        self,
        node_type: NodeType | None = None,
        path_prefix: str | None = None,
    ) -> list[str]:
        out = []
        for path, node in sorted(self._nodes.items()):
            if node_type is not None and node.node_type is not node_type:
                continue
            if path_prefix is not None and not path.startswith(path_prefix):
                continue
            out.append(path)
        return out

    def get_object(self, path: str) -> dict | None:
        node = self._nodes.get(path)
        if node is None:
            return None
        desc = node.self_describe()
        if node.node_type is NodeType.EQUIPMENT:
            desc["state"] = self._state.equipment_states[path].value
        return desc

    def traverse_links(self, path: str, direction: str = "children") -> list[str]:
        node = self._nodes.get(path)
        if node is None:
            return []
        if direction == "children":
            return list(node.children)
        if direction == "parent":
            return [node.parent_path] if node.parent_path else []
        raise ValueError("direction must be 'children' or 'parent'")

    def get_trace_window(
        self,
        equipment_path: str,
        parameter: str,
        *,
        start_time_s: float | None = None,
        end_time_s: float | None = None,
    ) -> dict | None:
        windows = self._traces.get((equipment_path, parameter))
        if not windows:
            return None
        merged: list[TraceWindow] = []
        for w in windows:
            if start_time_s is not None and w.end_time_s < start_time_s:
                continue
            if end_time_s is not None and w.start_time_s > end_time_s:
                continue
            merged.append(w)
        if not merged:
            return None
        values: list[float] = []
        for w in merged:
            values.extend(w.values)
        probe = TraceWindow(
            equipment_path=equipment_path,
            parameter=parameter,
            unit=merged[0].unit,
            sampling_rate_hz=merged[0].sampling_rate_hz,
            start_time_s=merged[0].start_time_s,
            values=tuple(values),
            process=merged[-1].process,
        )
        return {
            "equipment_path": probe.equipment_path,
            "parameter": probe.parameter,
            "unit": probe.unit,
            "sampling_rate_hz": probe.sampling_rate_hz,
            "start_time_s": probe.start_time_s,
            "end_time_s": probe.end_time_s,
            "statistics": probe.statistics(),
            "process": (
                {
                    "recipe_id": probe.process.recipe_id,
                    "step_index": probe.process.step_index,
                    "lot_id": probe.process.lot_id,
                    "wafer_id": probe.process.wafer_id,
                }
                if probe.process
                else None
            ),
            "n_values": len(probe.values),
        }

    def get_trace_values(
        self, equipment_path: str, parameter: str, limit: int = 200
    ) -> list[float]:
        windows = self._traces.get((equipment_path, parameter), [])
        values: list[float] = []
        for w in windows:
            values.extend(w.values)
        return values[-limit:]

    def list_alarms(self, active_only: bool = True) -> list[dict]:
        out = []
        for a in sorted(self._state.alarms.values(), key=lambda x: x.raised_at_s):
            if active_only and a.acknowledged:
                continue
            out.append(
                {
                    "alarm_id": a.alarm_id,
                    "equipment_path": a.equipment_path,
                    "code": a.code,
                    "message": a.message,
                    "raised_at_s": a.raised_at_s,
                    "acknowledged": a.acknowledged,
                }
            )
        return out

    def get_equipment_state(self, equipment_path: str) -> EquipmentState | None:
        return self._state.equipment_states.get(equipment_path)

    def get_setpoint(self, equipment_path: str, parameter: str) -> float | None:
        return self._state.setpoints.get((equipment_path, parameter))

    def get_node(self, path: str) -> EquipmentNode | None:
        """The immutable node object itself (authoring/validation surface)."""
        return self._nodes.get(path)

    def traced_parameters(self) -> list[tuple[str, str]]:
        """(equipment_path, parameter) pairs that have any trace data."""
        return sorted(self._traces.keys())

    def setpoints(self) -> dict[tuple[str, str], float]:
        """Current setpoint values, (equipment_path, parameter) keyed."""
        return dict(self._state.setpoints)

    def snapshot(self) -> dict:
        """JSON-safe full snapshot for evidence logging."""
        return json.loads(
            json.dumps(
                {
                    "nodes": {
                        p: n.self_describe() for p, n in sorted(self._nodes.items())
                    },
                    "equipment_states": {
                        p: s.value
                        for p, s in sorted(self._state.equipment_states.items())
                    },
                    "setpoints": {
                        f"{k[0]}::{k[1]}": v
                        for k, v in sorted(self._state.setpoints.items())
                    },
                    "alarms": self.list_alarms(active_only=False),
                },
                default=str,
            )
        )

    # --- internal mutation surface (used ONLY by actions.py after validation) ---

    def _apply_setpoint(
        self, equipment_path: str, parameter: str, value: float, at_s: float
    ) -> None:
        self._state.setpoints[(equipment_path, parameter)] = value
        self._state.event_log.append(
            {
                "kind": "setpoint_applied",
                "path": equipment_path,
                "parameter": parameter,
                "value": value,
                "at_s": at_s,
            }
        )

    def _transition_state(
        self, equipment_path: str, target: EquipmentState, at_s: float
    ) -> None:
        before = self._state.equipment_states[equipment_path]
        self._state.equipment_states[equipment_path] = target
        self._state.event_log.append(
            {
                "kind": "state_transition",
                "path": equipment_path,
                "from": before.value,
                "to": target.value,
                "at_s": at_s,
            }
        )

    def _acknowledge_alarm(self, alarm_id: str, at_s: float) -> None:
        a = self._state.alarms[alarm_id]
        self._state.alarms[alarm_id] = Alarm(
            alarm_id=a.alarm_id,
            equipment_path=a.equipment_path,
            code=a.code,
            message=a.message,
            raised_at_s=a.raised_at_s,
            acknowledged=True,
        )
        self._state.event_log.append(
            {"kind": "alarm_acknowledged", "alarm_id": alarm_id, "at_s": at_s}
        )

    def _raise_alarm(self, alarm: Alarm) -> None:
        self._state.alarms[alarm.alarm_id] = alarm

    def _set_process(self, process: ProcessContext | None) -> None:
        self._state.active_process = process

    @property
    def active_process(self) -> ProcessContext | None:
        return self._state.active_process

    @property
    def event_log(self) -> list[dict]:
        return list(self._state.event_log)
