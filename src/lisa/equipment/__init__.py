"""Equipment-operations agent domain pack.

E120-grounded ontology, typed read tools, validated action binding, and the
perceive-reason-propose-validate-act loop. Standards sources:
docs/semiconductor-equipment-standards.md (SEMI E10/E40/E90/E120/E125/E164).
Design order: docs/industrial-ontology-agent-design.md.
"""

from .actions import (
    ActionOutcome,
    ActionProposal,
    ActionRegistry,
    ApprovalClass,
)
from .agent import (
    AgentRunRecord,
    DeterministicOpsProvider,
    EquipmentAgentProvider,
    PerceptionPacket,
    perceive,
    run_agent_loop,
)
from .ontology import (
    EquipmentNode,
    EquipmentState,
    NodeType,
    ParameterDef,
)
from .store import Alarm, OntologyStore
from .synthetic import build_store, wetbench_tree
from .traces import ProcessContext, SensorReading, TraceWindow

__all__ = [
    "ActionOutcome",
    "ActionProposal",
    "ActionRegistry",
    "AgentRunRecord",
    "Alarm",
    "ApprovalClass",
    "DeterministicOpsProvider",
    "EquipmentAgentProvider",
    "EquipmentNode",
    "EquipmentState",
    "NodeType",
    "OntologyStore",
    "ParameterDef",
    "PerceptionPacket",
    "ProcessContext",
    "SensorReading",
    "TraceWindow",
    "build_store",
    "perceive",
    "run_agent_loop",
    "wetbench_tree",
]
