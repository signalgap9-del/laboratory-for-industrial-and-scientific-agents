"""Tests for lisa.equipment — ontology, action validation, agent loop."""

from __future__ import annotations

import json

import pytest

from lisa.equipment import (
    ActionProposal,
    ActionRegistry,
    DeterministicOpsProvider,
    EquipmentNode,
    EquipmentState,
    NodeType,
    OntologyStore,
    ParameterDef,
    SensorReading,
    TraceWindow,
    build_store,
    run_agent_loop,
    wetbench_tree,
)


def test_e120_tree_registration_and_traversal() -> None:
    store = OntologyStore()
    for node in wetbench_tree():
        store.register_node(node)
    assert store.traverse_links("WETBENCH01") == [
        "WETBENCH01/CHEM_BATH1",
        "WETBENCH01/DRYER1",
        "WETBENCH01/RINSE_TANK1",
    ]
    assert store.traverse_links("WETBENCH01/CHEM_BATH1") == ["WETBENCH01/CHEM_BATH1/HEATER1"]
    assert store.traverse_links("WETBENCH01/CHEM_BATH1/HEATER1", direction="parent") == ["WETBENCH01/CHEM_BATH1"]
    modules = store.search_objects(node_type=NodeType.MODULE)
    assert "WETBENCH01/RINSE_TANK1" in modules
    assert "WETBENCH01/CHEM_BATH1/HEATER1" not in modules


def test_node_depth_invariants_enforced() -> None:
    with pytest.raises(ValueError):
        EquipmentNode(path="TOO/DEEP/EQP", node_type=NodeType.EQUIPMENT)
    with pytest.raises(ValueError):
        EquipmentNode(path="FLATMODULE", node_type=NodeType.MODULE)


def test_orphan_registration_rejected() -> None:
    store = OntologyStore()
    with pytest.raises(ValueError):
        store.register_node(EquipmentNode(path="GHOST/MOD", node_type=NodeType.MODULE))


def test_uncontextualized_data_unrepresentable() -> None:
    with pytest.raises((TypeError, ValueError)):
        SensorReading(equipment_path="", parameter="x", value=1.0, unit="degC", timestamp_s=0.0)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        TraceWindow(
            equipment_path="WETBENCH01/CHEM_BATH1",
            parameter="bath_temp_c",
            unit="degC",
            sampling_rate_hz=0.0,
            start_time_s=0.0,
            values=(1.0,),
        )


def test_writable_parameter_requires_envelope() -> None:
    with pytest.raises(ValueError):
        ParameterDef("sp", "degC", "f8", 1.0, writable=True)


def test_trace_statistics_and_process_context() -> None:
    store = build_store("normal", seed=1)
    summary = store.get_trace_window("WETBENCH01/CHEM_BATH1", "bath_temp_c")
    assert summary is not None
    assert summary["statistics"]["count"] == 120
    assert abs(summary["statistics"]["mean"] - 65.0) < 0.5
    assert summary["process"]["recipe_id"] == "RCA_CLEAN_V2"
    assert summary["process"]["step_index"] == 3


def test_fixture_determinism() -> None:
    a = build_store("heater_degradation", seed=7)
    b = build_store("heater_degradation", seed=7)
    va = a.get_trace_values("WETBENCH01/CHEM_BATH1", "bath_temp_c")
    vb = b.get_trace_values("WETBENCH01/CHEM_BATH1", "bath_temp_c")
    assert va == vb and len(va) == 120


def test_setpoint_write_within_envelope_executes() -> None:
    store = build_store("normal", seed=1)
    reg = ActionRegistry()
    outcome = reg.execute(
        store,
        ActionProposal(
            action_type="adjust_setpoint",
            target_path="WETBENCH01/CHEM_BATH1",
            args={"parameter": "bath_temp_setpoint_c", "value": 70.0},
        ),
        at_s=2000.0,
    )
    assert outcome.status == "executed"
    assert store.get_setpoint("WETBENCH01/CHEM_BATH1", "bath_temp_setpoint_c") == 70.0


def test_setpoint_write_outside_envelope_rejected() -> None:
    store = build_store("normal", seed=1)
    reg = ActionRegistry()
    outcome = reg.execute(
        store,
        ActionProposal(
            action_type="adjust_setpoint",
            target_path="WETBENCH01/CHEM_BATH1",
            args={"parameter": "bath_temp_setpoint_c", "value": 120.0},
        ),
        at_s=2000.0,
    )
    assert outcome.status == "rejected"
    assert "envelope" in outcome.reason
    assert store.get_setpoint("WETBENCH01/CHEM_BATH1", "bath_temp_setpoint_c") == 65.0


def test_read_only_parameter_write_rejected() -> None:
    store = build_store("normal", seed=1)
    reg = ActionRegistry()
    outcome = reg.execute(
        store,
        ActionProposal(
            action_type="adjust_setpoint",
            target_path="WETBENCH01/CHEM_BATH1",
            args={"parameter": "bath_temp_c", "value": 40.0},
        ),
        at_s=2000.0,
    )
    assert outcome.status == "rejected"
    assert "read-only" in outcome.reason


def test_down_equipment_blocks_setpoint_writes() -> None:
    store = build_store("normal", seed=1)
    store._transition_state("WETBENCH01", EquipmentState.UNSCHEDULED_DOWNTIME, at_s=1500.0)
    reg = ActionRegistry()
    outcome = reg.execute(
        store,
        ActionProposal(
            action_type="adjust_setpoint",
            target_path="WETBENCH01/CHEM_BATH1",
            args={"parameter": "bath_temp_setpoint_c", "value": 60.0},
        ),
        at_s=2000.0,
    )
    assert outcome.status == "rejected"
    assert "down" in outcome.reason


def test_state_transition_staged_not_executed() -> None:
    store = build_store("normal", seed=1)
    reg = ActionRegistry()
    outcome = reg.execute(
        store,
        ActionProposal(
            action_type="transition_state",
            target_path="WETBENCH01",
            args={"target_state": "engineering"},
        ),
        at_s=2000.0,
    )
    assert outcome.status == "staged"
    assert store.get_equipment_state("WETBENCH01") is EquipmentState.STANDBY


def test_unknown_and_malformed_actions_rejected() -> None:
    store = build_store("normal", seed=1)
    reg = ActionRegistry()
    unknown = reg.execute(store, ActionProposal("fly_to_moon", "WETBENCH01", {}), at_s=1.0)
    assert unknown.status == "rejected"
    missing = reg.execute(store, ActionProposal("adjust_setpoint", "WETBENCH01/CHEM_BATH1", {"parameter": "x"}), at_s=1.0)
    assert missing.status == "rejected"
    assert "missing args" in missing.reason


def test_agent_loop_end_to_end_drift_scenario() -> None:
    store = build_store("heater_degradation", seed=42)
    record = run_agent_loop(
        store,
        DeterministicOpsProvider(),
        "assess bath thermal control and act within your authority",
        at_s=2000.0,
    )
    statuses = {(o["action_type"], o["status"]) for o in record.outcomes}
    assert ("acknowledge_alarm", "executed") in statuses
    assert ("adjust_setpoint", "executed") in statuses
    new_sp = store.get_setpoint("WETBENCH01/CHEM_BATH1", "bath_temp_setpoint_c")
    assert new_sp is not None and new_sp < 65.0  # counteracting upward drift
    alarms_after = store.list_alarms(active_only=True)
    assert alarms_after == []
    parsed = json.loads(record.to_json())
    assert parsed["instruction"].startswith("assess")
    assert len(parsed["outcomes"]) == len(parsed["proposals"])


def test_agent_loop_invalid_proposal_rejected_and_logged() -> None:
    class BadActorProvider:
        def decide(self, perception):
            return [
                ActionProposal(
                    action_type="adjust_setpoint",
                    target_path="WETBENCH01/CHEM_BATH1",
                    args={"parameter": "bath_temp_setpoint_c", "value": 999.0},
                    rationale="hallucinated confidence",
                )
            ]

    store = build_store("normal", seed=1)
    record = run_agent_loop(store, BadActorProvider(), "do something", at_s=2000.0)
    assert record.outcomes[0]["status"] == "rejected"
    assert "envelope" in record.outcomes[0]["reason"]
    assert store.get_setpoint("WETBENCH01/CHEM_BATH1", "bath_temp_setpoint_c") == 65.0


def test_structural_demo_narrative(capsys: pytest.CaptureFixture) -> None:
    from lisa.equipment.demo import main as demo_main

    demo_main()
    out = capsys.readouterr().out
    assert "SEMI E120 object model" in out
    assert "propose         : adjust_setpoint" in out
    assert "EXECUTED" in out
    assert "REJECTED -- value 999.0 outside envelope" in out
    assert "unchanged" in out
    assert "proposals total : 2  executed=2" in out


def test_structural_demo_deterministic(capsys: pytest.CaptureFixture) -> None:
    from lisa.equipment.demo import main as demo_main

    demo_main()
    first = capsys.readouterr().out
    demo_main()
    assert capsys.readouterr().out == first
