"""E120-derived equipment object model for the equipment-operations agent.

Standards basis (docs/semiconductor-equipment-standards.md):
    SEMI E120 (Common Equipment Model) — equipment/module/submodule object
        hierarchy with named parameters.
    SEMI E10 (RAM) — standardized equipment state model: productive, standby,
        engineering, scheduled/unscheduled downtime, non-scheduled.
    SEMI E125 (EqSD) — machine-readable self-description: nodes describe their
        own parameters with types and units.

Design invariant: implement the standards slice, extend only where silent.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum

from .envelope import LinearConstraint


class NodeType(Enum):
    """E120 containment levels."""

    EQUIPMENT = "equipment"
    MODULE = "module"
    SUBMODULE = "submodule"


class EquipmentState(Enum):
    """SEMI E10 equipment states (Reliability, Availability, Maintainability)."""

    PRODUCTIVE = "productive"
    STANDBY = "standby"
    ENGINEERING = "engineering"
    SCHEDULED_DOWNTIME = "scheduled_downtime"
    UNSCHEDULED_DOWNTIME = "unscheduled_downtime"
    NON_SCHEDULED = "non_scheduled"


_PATH_SEGMENT = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


@dataclass(frozen=True)
class ParameterDef:
    """A typed parameter as self-described by the equipment (E125 shape).

    Units and sampling rate are mandatory, not metadata: in this domain a
    measurement without unit and rate is noise (standards doc section 8).
    min/max define the operational envelope used by action validation; None
    means the parameter is read-only telemetry with no writable envelope.
    """

    name: str
    unit: str
    dtype: str  # "f8" | "i8" | "bool" | "str"
    sampling_rate_hz: float
    min_value: float | None = None
    max_value: float | None = None
    writable: bool = False

    def __post_init__(self) -> None:
        if not self.name or not self.unit:
            raise ValueError("parameter name and unit are mandatory")
        if self.sampling_rate_hz <= 0:
            raise ValueError("sampling rate must be positive")
        if self.writable and (self.min_value is None or self.max_value is None):
            raise ValueError("writable parameters must declare an envelope")
        if (
            self.min_value is not None
            and self.max_value is not None
            and self.min_value >= self.max_value
        ):
            raise ValueError("envelope min must be below max")


@dataclass(frozen=True)
class EquipmentNode:
    """One node in the E120 equipment tree.

    path is the hierarchical identity ("WETBENCH01/CHEM_BATH1/HEATER1").
    child paths are derived from registration order in the store; the node
    itself is immutable.
    """

    path: str
    node_type: NodeType
    parameters: tuple[ParameterDef, ...] = ()
    description: str = ""
    children: tuple[str, ...] = field(default_factory=tuple)
    envelope_constraints: tuple[LinearConstraint, ...] = ()

    def __post_init__(self) -> None:
        segments = self.path.split("/")
        if not all(_PATH_SEGMENT.match(s) for s in segments):
            raise ValueError(f"invalid E120 path: {self.path!r}")
        expected_depth = {
            NodeType.EQUIPMENT: 1,
            NodeType.MODULE: 2,
            NodeType.SUBMODULE: 3,
        }
        if len(segments) != expected_depth[self.node_type]:
            raise ValueError(
                f"{self.node_type.value} node must have depth {expected_depth[self.node_type]}, got {self.path!r}"
            )
        names = [p.name for p in self.parameters]
        if len(names) != len(set(names)):
            raise ValueError(f"duplicate parameter names on {self.path!r}")

    @property
    def parent_path(self) -> str | None:
        segments = self.path.split("/")
        return "/".join(segments[:-1]) if len(segments) > 1 else None

    def parameter(self, name: str) -> ParameterDef | None:
        for p in self.parameters:
            if p.name == name:
                return p
        return None

    def self_describe(self) -> dict:
        """E125-style machine-readable self description."""
        return {
            "path": self.path,
            "node_type": self.node_type.value,
            "description": self.description,
            "parameters": [
                {
                    "name": p.name,
                    "unit": p.unit,
                    "dtype": p.dtype,
                    "sampling_rate_hz": p.sampling_rate_hz,
                    "writable": p.writable,
                    "envelope": [p.min_value, p.max_value] if p.writable else None,
                }
                for p in self.parameters
            ],
            "children": list(self.children),
            "envelope_constraints": [
                {
                    "name": c.name,
                    "terms": [[var, coeff] for var, coeff in c.terms],
                    "op": c.op,
                    "bound": c.bound,
                    "active_states": list(c.active_states)
                    if c.active_states is not None
                    else None,
                    "provenance": {
                        "kind": c.provenance.kind.value,
                        "source": c.provenance.source,
                        "declared_at_s": c.provenance.declared_at_s,
                        "confidence": c.provenance.confidence,
                    },
                }
                for c in self.envelope_constraints
            ],
        }
