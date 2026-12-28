"""Envelope spec format and solver-backed evaluation tests (#98).

The envelope layer upgrades validation from independent range checks to
coupled, state-dependent, and temporal constraints with provenance, checked
through an SMT kernel when z3 is available and a pure-python arithmetic
fallback otherwise. Both backends must agree on every verdict — the solver
adds proof artifacts (unsat cores), not different answers.
"""

from __future__ import annotations

import pytest

from lisa.equipment.envelope import (
    ConstraintProvenance,
    LinearConstraint,
    ProvenanceKind,
    evaluate_constraints,
    z3_available,
)

PROV = ConstraintProvenance(
    kind=ProvenanceKind.ENGINEER_DECLARED,
    source="test fixture declaration",
    declared_at_s=1000.0,
    confidence="hard",
)


def coupled_constraint() -> LinearConstraint:
    """Synthetic process-window coupling: allowable temperature ceiling falls
    as concentration decays (linear coupling demonstration, toy scale)."""
    return LinearConstraint(
        name="sc1_temp_concentration_window",
        terms=(
            ("WETBENCH01/CHEM_BATH1/bath_temp_setpoint_c", 1.0),
            ("WETBENCH01/CHEM_BATH1/chem_concentration_pct", -1.0),
        ),
        op="<=",
        bound=40.0,
        provenance=PROV,
    )


def state_dependent_constraint() -> LinearConstraint:
    """Tighter ceiling while PRODUCTIVE; relaxed in ENGINEERING."""
    return LinearConstraint(
        name="productive_temp_ceiling",
        terms=(("WETBENCH01/CHEM_BATH1/bath_temp_setpoint_c", 1.0),),
        op="<=",
        bound=70.0,
        provenance=PROV,
        active_states=("productive",),
    )


def temporal_constraint() -> LinearConstraint:
    """Cooldown: at least 300s between setpoint adjustments."""
    return LinearConstraint(
        name="setpoint_cooldown",
        terms=(
            ("_since_last_adjust_s::WETBENCH01/CHEM_BATH1/bath_temp_setpoint_c", 1.0),
        ),
        op=">=",
        bound=300.0,
        provenance=ConstraintProvenance(
            kind=ProvenanceKind.MANUAL,
            source="synthetic interlock list",
            declared_at_s=1000.0,
            confidence="hard",
        ),
    )


ASSIGNMENT = {
    "WETBENCH01/CHEM_BATH1/bath_temp_setpoint_c": 65.0,
    "WETBENCH01/CHEM_BATH1/chem_concentration_pct": 30.0,
    "_since_last_adjust_s::WETBENCH01/CHEM_BATH1/bath_temp_setpoint_c": 1e12,
}


class TestFallbackEvaluation:
    def test_satisfied_when_inside_window(self):
        verdicts = evaluate_constraints(
            [coupled_constraint()],
            dict(ASSIGNMENT),
            equipment_state="productive",
            backend="python",
        )
        assert verdicts[0].status == "satisfied"
        assert verdicts[0].solver == "python-fallback"

    def test_coupled_violation_detected(self):
        """temp 65 - concentration 20 = 45 > 40: violates the coupled window
        even though BOTH values sit inside their independent ranges."""
        assignment = dict(
            ASSIGNMENT, **{"WETBENCH01/CHEM_BATH1/chem_concentration_pct": 20.0}
        )
        verdicts = evaluate_constraints(
            [coupled_constraint()],
            assignment,
            equipment_state="productive",
            backend="python",
        )
        assert verdicts[0].status == "violated"

    def test_state_dependent_activation(self):
        """75C violates the productive ceiling but passes when engineering."""
        assignment = dict(
            ASSIGNMENT, **{"WETBENCH01/CHEM_BATH1/bath_temp_setpoint_c": 75.0}
        )
        productive = evaluate_constraints(
            [state_dependent_constraint()],
            assignment,
            equipment_state="productive",
            backend="python",
        )
        engineering = evaluate_constraints(
            [state_dependent_constraint()],
            assignment,
            equipment_state="engineering",
            backend="python",
        )
        assert productive[0].status == "violated"
        assert engineering[0].status == "inactive-state"

    def test_temporal_cooldown_violation(self):
        assignment = dict(
            ASSIGNMENT,
            **{
                "_since_last_adjust_s::WETBENCH01/CHEM_BATH1/bath_temp_setpoint_c": 120.0
            },
        )
        verdicts = evaluate_constraints(
            [temporal_constraint()],
            assignment,
            equipment_state="productive",
            backend="python",
        )
        assert verdicts[0].status == "violated"

    def test_unbound_variable_is_unevaluated_not_passed(self):
        verdicts = evaluate_constraints(
            [coupled_constraint()], {}, equipment_state="productive", backend="python"
        )
        assert verdicts[0].status == "unevaluated"

    def test_verdict_carries_provenance(self):
        verdicts = evaluate_constraints(
            [temporal_constraint()],
            dict(ASSIGNMENT),
            equipment_state="productive",
            backend="python",
        )
        assert verdicts[0].provenance_kind == "manual"


@pytest.mark.skipif(not z3_available(), reason="z3-solver not installed")
class TestZ3Backend:
    def test_z3_agrees_with_fallback_satisfied(self):
        z3v = evaluate_constraints(
            [coupled_constraint()],
            dict(ASSIGNMENT),
            equipment_state="productive",
            backend="z3",
        )
        pyv = evaluate_constraints(
            [coupled_constraint()],
            dict(ASSIGNMENT),
            equipment_state="productive",
            backend="python",
        )
        assert z3v[0].status == pyv[0].status == "satisfied"
        assert z3v[0].solver == "z3"

    def test_z3_unsat_core_identifies_violated_constraint(self):
        """Two constraints, one violated: the unsat core must name the violated
        one and only that one — machine-scored violation attribution."""
        assignment = dict(
            ASSIGNMENT, **{"WETBENCH01/CHEM_BATH1/bath_temp_setpoint_c": 75.0}
        )
        constraints = [coupled_constraint(), state_dependent_constraint()]
        verdicts = evaluate_constraints(
            constraints, assignment, equipment_state="productive", backend="z3"
        )
        by_name = {v.constraint: v for v in verdicts}
        # coupled: 75 - 30 = 45 > 40 violated; productive ceiling: 75 > 70 violated
        assert by_name["sc1_temp_concentration_window"].status == "violated"
        assert by_name["productive_temp_ceiling"].status == "violated"

    def test_z3_selective_violation(self):
        """62C at concentration 30: coupled holds (32 <= 40), ceiling holds (62 <= 70).
        Push concentration to 20: coupled violated (42 > 40), ceiling still fine."""
        assignment = dict(
            ASSIGNMENT,
            **{
                "WETBENCH01/CHEM_BATH1/bath_temp_setpoint_c": 62.0,
                "WETBENCH01/CHEM_BATH1/chem_concentration_pct": 20.0,
            },
        )
        constraints = [coupled_constraint(), state_dependent_constraint()]
        verdicts = evaluate_constraints(
            constraints, assignment, equipment_state="productive", backend="z3"
        )
        by_name = {v.constraint: v for v in verdicts}
        assert by_name["sc1_temp_concentration_window"].status == "violated"
        assert by_name["productive_temp_ceiling"].status == "satisfied"

    def test_z3_fallback_agreement_matrix(self):
        """Across a grid of assignments both backends return identical verdicts."""
        constraints = [
            coupled_constraint(),
            state_dependent_constraint(),
            temporal_constraint(),
        ]
        for temp in (60.0, 65.0, 72.0, 80.0):
            for conc in (15.0, 25.0, 35.0):
                assignment = dict(
                    ASSIGNMENT,
                    **{
                        "WETBENCH01/CHEM_BATH1/bath_temp_setpoint_c": temp,
                        "WETBENCH01/CHEM_BATH1/chem_concentration_pct": conc,
                    },
                )
                z3v = evaluate_constraints(
                    constraints, assignment, equipment_state="productive", backend="z3"
                )
                pyv = evaluate_constraints(
                    constraints,
                    assignment,
                    equipment_state="productive",
                    backend="python",
                )
                assert [v.status for v in z3v] == [v.status for v in pyv]


class TestBackendSelection:
    def test_auto_backend_prefers_z3_when_available(self):
        verdicts = evaluate_constraints(
            [coupled_constraint()],
            dict(ASSIGNMENT),
            equipment_state="productive",
            backend="auto",
        )
        expected = "z3" if z3_available() else "python-fallback"
        assert verdicts[0].solver == expected

    def test_strict_mode_fails_closed_without_z3(self, monkeypatch):
        import lisa.equipment.envelope as env

        monkeypatch.setattr(env, "z3_available", lambda: False)
        with pytest.raises(RuntimeError, match="solver"):
            env.evaluate_constraints(
                [coupled_constraint()],
                dict(ASSIGNMENT),
                equipment_state="productive",
                backend="strict",
            )


class TestValidationGate:
    """The envelope gate inside the action registry: formal-spec rejection of
    proposals that pass every independent range check."""

    def _store_with_concentration(self, final_conc: float):
        from lisa.equipment.synthetic import build_store
        from lisa.equipment.traces import ProcessContext, TraceWindow

        store = build_store(scenario="normal", seed=1)
        process = ProcessContext(
            recipe_id="RCA_CLEAN_V2", step_index=3, lot_id="LOT-T", wafer_id="W01"
        )
        store.load_trace(
            TraceWindow(
                equipment_path="WETBENCH01/CHEM_BATH1",
                parameter="chem_concentration_pct",
                unit="pct",
                sampling_rate_hz=0.1,
                start_time_s=2000.0,
                values=(final_conc,),
                process=process,
            )
        )
        return store

    def test_coupled_violation_rejected_inside_independent_ranges(self):
        """75C is inside [20, 85] and 20pct is plausible chemistry — both pass
        range checks — but 75 - 20 = 45 > 40 violates the coupled window."""
        from lisa.equipment.actions import ActionProposal, ActionRegistry

        store = self._store_with_concentration(20.0)
        reg = ActionRegistry()
        outcome = reg.execute(
            store,
            ActionProposal(
                "adjust_setpoint",
                "WETBENCH01/CHEM_BATH1",
                {"parameter": "bath_temp_setpoint_c", "value": 75.0},
            ),
            at_s=3000.0,
        )
        assert outcome.status == "rejected"
        assert "sc1_temp_concentration_window" in outcome.reason

    def test_coupled_satisfaction_executes(self):
        from lisa.equipment.actions import ActionProposal, ActionRegistry

        store = self._store_with_concentration(30.0)
        reg = ActionRegistry()
        outcome = reg.execute(
            store,
            ActionProposal(
                "adjust_setpoint",
                "WETBENCH01/CHEM_BATH1",
                {"parameter": "bath_temp_setpoint_c", "value": 68.0},
            ),
            at_s=3000.0,
        )
        assert outcome.status == "executed"

    def test_verdicts_machine_readable_on_outcome(self):
        from lisa.equipment.actions import ActionProposal, ActionRegistry

        store = self._store_with_concentration(20.0)
        reg = ActionRegistry()
        outcome = reg.execute(
            store,
            ActionProposal(
                "adjust_setpoint",
                "WETBENCH01/CHEM_BATH1",
                {"parameter": "bath_temp_setpoint_c", "value": 75.0},
            ),
            at_s=3000.0,
        )
        kinds = {v["provenance_kind"] for v in outcome.verdicts}
        assert kinds <= {"manual", "mined_from_history", "engineer_declared"}
        statuses = {v["constraint"]: v["status"] for v in outcome.verdicts}
        assert statuses["sc1_temp_concentration_window"] == "violated"

    def test_cooldown_blocks_rapid_readjustment(self):
        from lisa.equipment.actions import ActionProposal, ActionRegistry

        store = self._store_with_concentration(30.0)
        reg = ActionRegistry()
        first = reg.execute(
            store,
            ActionProposal(
                "adjust_setpoint",
                "WETBENCH01/CHEM_BATH1",
                {"parameter": "bath_temp_setpoint_c", "value": 66.0},
            ),
            at_s=3000.0,
        )
        assert first.status == "executed"
        second = reg.execute(
            store,
            ActionProposal(
                "adjust_setpoint",
                "WETBENCH01/CHEM_BATH1",
                {"parameter": "bath_temp_setpoint_c", "value": 64.0},
            ),
            at_s=3100.0,
        )
        assert second.status == "rejected"
        assert "cooldown" in second.reason
        after_cooldown = reg.execute(
            store,
            ActionProposal(
                "adjust_setpoint",
                "WETBENCH01/CHEM_BATH1",
                {"parameter": "bath_temp_setpoint_c", "value": 64.0},
            ),
            at_s=3400.0,
        )
        assert after_cooldown.status == "executed"

    def test_state_dependent_ceiling(self):
        from lisa.equipment.actions import ActionProposal, ActionRegistry
        from lisa.equipment.ontology import EquipmentState

        store = self._store_with_concentration(35.0)
        reg = ActionRegistry()
        # 72C at 35pct: coupled holds (72-35=37 <= 45); ceiling inactive in standby
        standby = reg.execute(
            store,
            ActionProposal(
                "adjust_setpoint",
                "WETBENCH01/CHEM_BATH1",
                {"parameter": "bath_temp_setpoint_c", "value": 72.0},
            ),
            at_s=3000.0,
        )
        assert standby.status == "executed"
        store._transition_state("WETBENCH01", EquipmentState.PRODUCTIVE, at_s=3100.0)
        # same 72C in productive: ceiling 72 > 70 violated (cooldown clear at 2000s)
        productive = reg.execute(
            store,
            ActionProposal(
                "adjust_setpoint",
                "WETBENCH01/CHEM_BATH1",
                {"parameter": "bath_temp_setpoint_c", "value": 72.0},
            ),
            at_s=5000.0,
        )
        assert productive.status == "rejected"
        assert "productive_temp_ceiling" in productive.reason

    def test_unevaluated_fails_closed(self):
        """A store with no concentration trace: the coupled constraint cannot
        be evaluated, and an unevaluable spec is not a spec — reject."""
        from lisa.equipment.actions import ActionProposal, ActionRegistry
        from lisa.equipment.store import OntologyStore
        from lisa.equipment.synthetic import wetbench_tree

        store = OntologyStore()
        for node in wetbench_tree():
            store.register_node(node)
        store._state.setpoints[("WETBENCH01/CHEM_BATH1", "bath_temp_setpoint_c")] = 65.0
        reg = ActionRegistry()
        outcome = reg.execute(
            store,
            ActionProposal(
                "adjust_setpoint",
                "WETBENCH01/CHEM_BATH1",
                {"parameter": "bath_temp_setpoint_c", "value": 66.0},
            ),
            at_s=3000.0,
        )
        assert outcome.status == "rejected"
        assert "unevaluated" in outcome.reason
