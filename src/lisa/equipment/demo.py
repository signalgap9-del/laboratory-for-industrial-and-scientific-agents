"""End-to-end structural demo of the equipment agent.

Runs offline, deterministic. Shows the full loop as a readable narrative:
equipment tree -> scenario state -> perception -> proposals ->
validation verdicts (with reject reasons) -> execution -> final state.

    PYTHONPATH=src python -m lisa.equipment.demo
"""

from __future__ import annotations

from lisa.equipment import (
    ActionProposal,
    ActionRegistry,
    DeterministicOpsProvider,
    build_store,
    run_agent_loop,
    wetbench_tree,
)

EQP = "WETBENCH01"
BATH = "WETBENCH01/CHEM_BATH1"


def _line(char: str = "-", n: int = 68) -> str:
    return char * n


def main() -> None:
    print(_line("="))
    print("LISA equipment-agent structural demo (offline, seeded)")
    print(_line("="))

    print("\n[1] EQUIPMENT ONTOLOGY -- SEMI E120 object model")
    for node in wetbench_tree():
        print(f"    {node.path:<38} [{node.node_type.value}] {node.description}")

    store = build_store("heater_degradation", seed=42)
    print("\n[2] SCENARIO -- heater degradation injected into the bath trace")
    print(f"    equipment state : {store.get_equipment_state(EQP).value}")
    for alarm in store.list_alarms(active_only=True):
        print(f"    ACTIVE ALARM    : {alarm}")
    summary = store.get_trace_window(BATH, "bath_temp_c")
    stats = summary["statistics"]
    print(
        f"    bath_temp_c     : mean={stats['mean']:.2f}C over n={stats['count']} samples"
        f" (setpoint {store.get_setpoint(BATH, 'bath_temp_setpoint_c')}C, recipe {summary['process']['recipe_id']})"
    )

    print(
        "\n[3] AGENT TURN -- perceive -> reason -> propose -> validate -> execute/reject"
    )
    record = run_agent_loop(
        store,
        DeterministicOpsProvider(),
        "assess bath thermal control and act within your authority",
        at_s=2000.0,
    )
    print(
        f"    perception      : {len(record.perception['active_alarms'])} active alarm(s),"
        f" {record.perception['n_trace_summaries']} trace summaries"
    )
    for prop, outcome in zip(record.proposals, record.outcomes):
        verdict = outcome["status"].upper()
        print(
            f"    propose         : {prop['action_type']} {prop['target_path']} {prop['args']}"
        )
        print(
            f"    validate        : {verdict}"
            + (
                f" -- {outcome['reason']}"
                if outcome["status"] != "executed"
                else " -- inside envelope, authority AUTO"
            )
        )

    print("\n[4] ADVERSARIAL PROPOSAL -- bad actor demands 999C setpoint")
    reg = ActionRegistry()
    hostile = reg.execute(
        store,
        ActionProposal(
            action_type="adjust_setpoint",
            target_path=BATH,
            args={"parameter": "bath_temp_setpoint_c", "value": 999.0},
            rationale="operator override",
        ),
        at_s=2001.0,
    )
    print(f"    validate        : {hostile.status.upper()} -- {hostile.reason}")
    print(
        f"    setpoint now    : {store.get_setpoint(BATH, 'bath_temp_setpoint_c')}C (unchanged -- rejection is structural, not advisory)"
    )

    print(
        "\n[4b] SPEC VIOLATION -- 76C passes every independent range, violates the coupled window"
    )
    sneaky = reg.execute(
        store,
        ActionProposal(
            action_type="adjust_setpoint",
            target_path=BATH,
            args={"parameter": "bath_temp_setpoint_c", "value": 76.0},
            rationale="inside [20, 85] so this must be fine",
        ),
        at_s=2400.0,
    )
    print(f"    validate        : {sneaky.status.upper()} -- {sneaky.reason}")
    for v in sneaky.verdicts:
        print(
            f"      verdict       : {v['constraint']:<34} {v['status']:<12} [{v['solver']}, provenance={v['provenance_kind']}]"
        )

    print("\n[5] RUN ACCOUNTING -- machine-scored record of the turn")
    print(
        f"    proposals total : {record.proposals_total}  executed={record.proposals_executed}"
        f"  rejected={record.proposals_rejected}  staged={record.proposals_staged}"
    )
    print(
        f"    final state     : {store.get_equipment_state(EQP).value},"
        f" active alarms={len(store.list_alarms(active_only=True))},"
        f" bath setpoint={store.get_setpoint(BATH, 'bath_temp_setpoint_c')}C"
    )
    print("\nStructure: proposer never writes the ontology. Every write passes the")
    print("validation gate; approval-class actions stage for humans; the rest is log.")
    print(_line("="))


if __name__ == "__main__":
    main()
