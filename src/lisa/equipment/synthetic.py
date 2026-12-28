"""Synthetic wet-process tool fixture: deterministic equipment tree + traces.

A single-wafer wet bench (the mid-tier Korean equipment-maker domain —
cleaning/wet process per docs/semiconductor-equipment-ai-evidence.md) with
chem bath, rinse tank, and dryer modules. Trace scenarios are deterministic
from seed: normal operation, heater degradation (temperature drift), and
concentration decay. Doubles as the frozen fixture source for equipment-ops
evaluation follow-ons.
"""

from __future__ import annotations

import math
import random

from .envelope import ConstraintProvenance, LinearConstraint, ProvenanceKind
from .ontology import EquipmentNode, NodeType, ParameterDef
from .store import Alarm, OntologyStore
from .traces import ProcessContext, TraceWindow


def wetbench_tree() -> list[EquipmentNode]:
    """E120 hierarchy for the synthetic wet bench."""
    return [
        EquipmentNode(
            path="WETBENCH01",
            node_type=NodeType.EQUIPMENT,
            description="single-wafer wet cleaning bench, RCA lineage",
        ),
        EquipmentNode(
            path="WETBENCH01/CHEM_BATH1",
            node_type=NodeType.MODULE,
            description="SC-1 clean bath (NH4OH:H2O2:H2O, RCA-1 particle/organic removal, 60-80C operating range)",
            parameters=(
                ParameterDef(
                    "bath_temp_c", "degC", "f8", 1.0, min_value=None, max_value=None
                ),
                ParameterDef(
                    "bath_temp_setpoint_c",
                    "degC",
                    "f8",
                    1.0,
                    min_value=20.0,
                    max_value=85.0,
                    writable=True,
                ),
                ParameterDef("chem_concentration_pct", "pct", "f8", 0.1),
                ParameterDef("liquid_level_mm", "mm", "f8", 1.0),
            ),
            envelope_constraints=(
                LinearConstraint(
                    name="sc1_temp_concentration_window",
                    terms=(
                        ("WETBENCH01/CHEM_BATH1/bath_temp_setpoint_c", 1.0),
                        ("WETBENCH01/CHEM_BATH1/chem_concentration_pct", -1.0),
                    ),
                    op="<=",
                    bound=45.0,
                    provenance=ConstraintProvenance(
                        kind=ProvenanceKind.ENGINEER_DECLARED,
                        source="synthetic fixture: toy linear process-window coupling, demonstration semantics only",
                        declared_at_s=1000.0,
                        confidence="hard",
                    ),
                ),
                LinearConstraint(
                    name="productive_temp_ceiling",
                    terms=(("WETBENCH01/CHEM_BATH1/bath_temp_setpoint_c", 1.0),),
                    op="<=",
                    bound=70.0,
                    provenance=ConstraintProvenance(
                        kind=ProvenanceKind.ENGINEER_DECLARED,
                        source="synthetic fixture: production-state tightening demonstration",
                        declared_at_s=1000.0,
                        confidence="hard",
                    ),
                    active_states=("productive",),
                ),
                LinearConstraint(
                    name="setpoint_cooldown",
                    terms=(
                        (
                            "_since_last_adjust_s::WETBENCH01/CHEM_BATH1/bath_temp_setpoint_c",
                            1.0,
                        ),
                    ),
                    op=">=",
                    bound=300.0,
                    provenance=ConstraintProvenance(
                        kind=ProvenanceKind.MANUAL,
                        source="synthetic fixture: interlock-style cooldown demonstration",
                        declared_at_s=1000.0,
                        confidence="hard",
                    ),
                ),
            ),
        ),
        EquipmentNode(
            path="WETBENCH01/CHEM_BATH1/HEATER1",
            node_type=NodeType.SUBMODULE,
            description="bath heater submodule",
            parameters=(
                ParameterDef("heater_power_w", "W", "f8", 1.0),
                ParameterDef("duty_cycle_pct", "pct", "f8", 1.0),
            ),
        ),
        EquipmentNode(
            path="WETBENCH01/RINSE_TANK1",
            node_type=NodeType.MODULE,
            description="DI water rinse tank (ultrapure water, 18.2 Mohm-cm target resistivity)",
            parameters=(
                ParameterDef("rinse_temp_c", "degC", "f8", 1.0),
                ParameterDef(
                    "flow_rate_lpm", "lpm", "f8", 1.0, min_value=None, max_value=None
                ),
                ParameterDef(
                    "flow_rate_setpoint_lpm",
                    "lpm",
                    "f8",
                    1.0,
                    min_value=2.0,
                    max_value=20.0,
                    writable=True,
                ),
                ParameterDef("resistivity_mohm_cm", "Mohm-cm", "f8", 1.0),
            ),
        ),
        EquipmentNode(
            path="WETBENCH01/DRYER1",
            node_type=NodeType.MODULE,
            description="spin-rinse dryer with N2 purge (Marangoni-class drying)",
            parameters=(
                ParameterDef("spin_speed_rpm", "rpm", "f8", 10.0),
                ParameterDef("n2_flow_lpm", "lpm", "f8", 1.0),
            ),
        ),
    ]


def build_store(scenario: str = "heater_degradation", seed: int = 42) -> OntologyStore:
    """A store populated with the wet bench tree, traces, and scenario alarms."""
    store = OntologyStore()
    for node in wetbench_tree():
        store.register_node(node)
    _load_traces(store, scenario, seed)
    _apply_scenario_alarms(store, scenario)
    store._state.setpoints[("WETBENCH01/CHEM_BATH1", "bath_temp_setpoint_c")] = 65.0
    store._state.setpoints[("WETBENCH01/RINSE_TANK1", "flow_rate_setpoint_lpm")] = 12.0
    return store


def _load_traces(store: OntologyStore, scenario: str, seed: int) -> None:
    rng = random.Random(seed)
    process = ProcessContext(
        recipe_id="RCA_CLEAN_V2", step_index=3, lot_id="LOT-2026-014", wafer_id="W07"
    )
    n = 120  # 2 minutes at 1 Hz
    t0 = 1000.0

    def series(fn, noise=0.05):
        return tuple(fn(t) + rng.gauss(0.0, noise) for t in range(n))

    if scenario == "heater_degradation":
        temp_fn = lambda t: 65.0 + 0.02 * t + 0.4 * math.sin(t / 9.0)
        power_fn = lambda t: (
            480.0 + 6.0 * t
        )  # controller compensating harder and harder
    elif scenario == "concentration_decay":
        temp_fn = lambda t: 65.0 + 0.3 * math.sin(t / 15.0)
        power_fn = lambda t: 500.0
    else:  # normal
        temp_fn = lambda t: 65.0 + 0.2 * math.sin(t / 12.0)
        power_fn = lambda t: 500.0

    conc_slope = -0.004 if scenario == "concentration_decay" else -0.0002

    traces = [
        ("WETBENCH01/CHEM_BATH1", "bath_temp_c", "degC", series(temp_fn)),
        (
            "WETBENCH01/CHEM_BATH1",
            "chem_concentration_pct",
            "pct",
            series(lambda t: 30.0 + conc_slope * t, noise=0.02),
        ),
        (
            "WETBENCH01/CHEM_BATH1",
            "liquid_level_mm",
            "mm",
            series(lambda t: 148.0 - 0.005 * t, noise=0.1),
        ),
        (
            "WETBENCH01/CHEM_BATH1/HEATER1",
            "heater_power_w",
            "W",
            series(power_fn, noise=8.0),
        ),
        (
            "WETBENCH01/CHEM_BATH1/HEATER1",
            "duty_cycle_pct",
            "pct",
            series(lambda t: 62.0 + 0.03 * t, noise=0.5),
        ),
        (
            "WETBENCH01/RINSE_TANK1",
            "rinse_temp_c",
            "degC",
            series(lambda t: 22.0 + 0.1 * math.sin(t / 20.0)),
        ),
        (
            "WETBENCH01/RINSE_TANK1",
            "flow_rate_lpm",
            "lpm",
            series(lambda t: 12.0, noise=0.15),
        ),
        (
            "WETBENCH01/RINSE_TANK1",
            "resistivity_mohm_cm",
            "Mohm-cm",
            series(lambda t: 18.1, noise=0.15),
        ),
        (
            "WETBENCH01/DRYER1",
            "spin_speed_rpm",
            "rpm",
            series(lambda t: 0.0, noise=0.0),
        ),
        ("WETBENCH01/DRYER1", "n2_flow_lpm", "lpm", series(lambda t: 45.0, noise=0.4)),
    ]
    for path, param, unit, values in traces:
        store.load_trace(
            TraceWindow(
                equipment_path=path,
                parameter=param,
                unit=unit,
                sampling_rate_hz=1.0,
                start_time_s=t0,
                values=tuple(float(v) for v in values),
                process=process,
            )
        )


def _apply_scenario_alarms(store: OntologyStore, scenario: str) -> None:
    if scenario == "heater_degradation":
        store._raise_alarm(
            Alarm(
                alarm_id="ALM-0042",
                equipment_path="WETBENCH01/CHEM_BATH1/HEATER1",
                code="TEMP_CTRL_WARN",
                message="bath temperature control effort trending high",
                raised_at_s=1100.0,
            )
        )
    elif scenario == "concentration_decay":
        store._raise_alarm(
            Alarm(
                alarm_id="ALM-0051",
                equipment_path="WETBENCH01/CHEM_BATH1",
                code="CHEM_CONC_LOW",
                message="chemical concentration approaching lower control limit",
                raised_at_s=1100.0,
            )
        )
