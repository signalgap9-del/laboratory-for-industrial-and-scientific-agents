"""Solver-backed operating-envelope constraints for action validation (#98).

Upgrades envelope validation from independent range checks to formal
specifications: coupled constraints (process-window intersections across
parameters), state-dependent constraints (conditioned on the E10 equipment
state), and temporal constraints (cooldown/sequencing), each carrying
machine-readable provenance.

Semantics: at validation time every variable is a constant — the proposed
action value, current telemetry, or a derived temporal quantity. The system
is therefore fully determined; the solver's role is a proof-carrying kernel,
not search. z3's unsat core attributes a violation to exactly the constraint
set that fails, which is what machine-scored verdicts are built from. The
pure-python fallback evaluates the same arithmetic and must agree with z3 on
every verdict; the solver adds proof artifacts, not different answers.

Boundary (employer rule): constraint semantics here are textbook-scale
demonstrations. Operationally deep process knowledge does not enter this
repository.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

_OPS = ("<=", ">=", "==")


class ProvenanceKind(Enum):
    """Where a constraint came from. The spec-vs-implementation gap is the
    known failure mode of formal verification in practice — a wrong spec
    proves the wrong thing — so provenance is mandatory, not metadata."""

    MANUAL = "manual"  # vendor manual / interlock list
    MINED_FROM_HISTORY = (
        "mined_from_history"  # statistical extraction from trace history
    )
    ENGINEER_DECLARED = "engineer_declared"  # entered by a process/equipment engineer


@dataclass(frozen=True)
class ConstraintProvenance:
    kind: ProvenanceKind
    source: str
    declared_at_s: float | None
    confidence: str  # "hard" = interlock-grade, "soft" = advisory window


@dataclass(frozen=True)
class LinearConstraint:
    """A coupled operating-envelope constraint: sum(coeff_i * var_i) <op> bound.

    Variables are qualified parameter ids ("NODE_PATH/param"). Derived
    temporal variables use the prefix "_since_last_adjust_s::" and are
    injected by the validation context. active_states holds E10 state values;
    None means the constraint is always active.
    """

    name: str
    terms: tuple[tuple[str, float], ...]
    op: str
    bound: float
    provenance: ConstraintProvenance
    active_states: tuple[str, ...] | None = None

    def __post_init__(self) -> None:
        if self.op not in _OPS:
            raise ValueError(f"op must be one of {_OPS}")
        if not self.terms:
            raise ValueError("constraint must reference at least one variable")
        if not self.name:
            raise ValueError("constraint name is mandatory")

    def applies_in_state(self, equipment_state: str) -> bool:
        return self.active_states is None or equipment_state in self.active_states


@dataclass(frozen=True)
class ConstraintVerdict:
    """Machine-scored outcome of evaluating one constraint."""

    constraint: str
    status: str  # "satisfied" | "violated" | "unevaluated" | "inactive-state"
    solver: str  # "z3" | "python-fallback"
    detail: str
    provenance_kind: str

    def as_dict(self) -> dict:
        return {
            "constraint": self.constraint,
            "status": self.status,
            "solver": self.solver,
            "detail": self.detail,
            "provenance_kind": self.provenance_kind,
        }


def z3_available() -> bool:
    try:
        import z3  # noqa: F401

        return True
    except ImportError:
        return False


def _linear_value(
    constraint: LinearConstraint, assignment: dict[str, float]
) -> float | None:
    """Evaluate the linear form under the assignment; None if any variable is unbound."""
    total = 0.0
    for var, coeff in constraint.terms:
        if var not in assignment:
            return None
        total += coeff * assignment[var]
    return total


def _relation_holds(value: float, op: str, bound: float, eps: float = 1e-9) -> bool:
    if op == "<=":
        return value <= bound + eps
    if op == ">=":
        return value >= bound - eps
    return abs(value - bound) <= eps


def _evaluate_python(
    constraints: list[LinearConstraint],
    assignment: dict[str, float],
    equipment_state: str,
) -> list[ConstraintVerdict]:
    verdicts = []
    for c in constraints:
        if not c.applies_in_state(equipment_state):
            verdicts.append(
                ConstraintVerdict(
                    c.name,
                    "inactive-state",
                    "python-fallback",
                    f"not active in state {equipment_state!r}",
                    c.provenance.kind.value,
                )
            )
            continue
        value = _linear_value(c, assignment)
        if value is None:
            missing = [var for var, _ in c.terms if var not in assignment]
            verdicts.append(
                ConstraintVerdict(
                    c.name,
                    "unevaluated",
                    "python-fallback",
                    f"unbound variables: {missing}",
                    c.provenance.kind.value,
                )
            )
            continue
        holds = _relation_holds(value, c.op, c.bound)
        verdicts.append(
            ConstraintVerdict(
                c.name,
                "satisfied" if holds else "violated",
                "python-fallback",
                f"value {value:.6g} {c.op} bound {c.bound:.6g}: {holds}",
                c.provenance.kind.value,
            )
        )
    return verdicts


def _evaluate_z3(
    constraints: list[LinearConstraint],
    assignment: dict[str, float],
    equipment_state: str,
) -> list[ConstraintVerdict]:
    import z3

    active = [c for c in constraints if c.applies_in_state(equipment_state)]
    inactive = [c for c in constraints if not c.applies_in_state(equipment_state)]

    solver = z3.Solver()
    zvars: dict[str, object] = {}
    for i, (var, val) in enumerate(sorted(assignment.items())):
        zv = z3.Real(f"v{i}")
        solver.add(zv == val)
        zvars[var] = zv

    evaluable: list[LinearConstraint] = []
    verdicts: list[ConstraintVerdict] = []
    for c in inactive:
        verdicts.append(
            ConstraintVerdict(
                c.name,
                "inactive-state",
                "z3",
                f"not active in state {equipment_state!r}",
                c.provenance.kind.value,
            )
        )
    for c in active:
        missing = [var for var, _ in c.terms if var not in zvars]
        if missing:
            verdicts.append(
                ConstraintVerdict(
                    c.name,
                    "unevaluated",
                    "z3",
                    f"unbound variables: {missing}",
                    c.provenance.kind.value,
                )
            )
            continue
        terms = sum((coeff * zvars[var] for var, coeff in c.terms), 0)
        if c.op == "<=":
            rel = terms <= c.bound
        elif c.op == ">=":
            rel = terms >= c.bound
        else:
            rel = terms == c.bound
        solver.assert_and_track(rel, c.name)
        evaluable.append(c)

    result = solver.check()
    core_names: set[str] = set()
    if result == z3.unsat:
        core_names = {str(p) for p in solver.unsat_core()}

    by_name: dict[str, ConstraintVerdict] = {v.constraint: v for v in verdicts}
    for c in evaluable:
        if result == z3.unsat and c.name in core_names:
            by_name[c.name] = ConstraintVerdict(
                c.name,
                "violated",
                "z3",
                f"in unsat core (proof kernel: z3 {z3.get_version_string()})",
                c.provenance.kind.value,
            )
        elif result == z3.unsat:
            # UNSAT system but this constraint is not in the core: it does not
            # participate in the violation. Note: with a fully-determined
            # assignment every violated constraint appears in some minimal
            # core; z3 returns one core, so a violated constraint outside the
            # returned core is reported satisfied-with-caveat only if it truly
            # holds — cross-checked against the arithmetic value.
            value = _linear_value(c, assignment)
            holds = _relation_holds(value, c.op, c.bound) if value is not None else True
            if holds:
                by_name[c.name] = ConstraintVerdict(
                    c.name,
                    "satisfied",
                    "z3",
                    "consistent with assignment",
                    c.provenance.kind.value,
                )
            else:
                by_name[c.name] = ConstraintVerdict(
                    c.name,
                    "violated",
                    "z3",
                    "arithmetically false under assignment (outside returned core)",
                    c.provenance.kind.value,
                )
        elif result == z3.sat:
            by_name[c.name] = ConstraintVerdict(
                c.name,
                "satisfied",
                "z3",
                "model exists consistent with all constraints",
                c.provenance.kind.value,
            )
        else:
            by_name[c.name] = ConstraintVerdict(
                c.name,
                "unevaluated",
                "z3",
                "solver returned unknown",
                c.provenance.kind.value,
            )

    # Preserve input order; every constraint is guaranteed a verdict above.
    return [by_name[c.name] for c in constraints]


def evaluate_constraints(
    constraints: list[LinearConstraint] | tuple[LinearConstraint, ...],
    assignment: dict[str, float],
    equipment_state: str,
    backend: str = "auto",
) -> list[ConstraintVerdict]:
    """Evaluate constraints under a fully-determined assignment.

    backend: "z3" (proof kernel, requires z3-solver), "python" (arithmetic
    fallback), "auto" (z3 when available), "strict" (z3 or fail closed —
    validation refuses rather than degrades).
    """
    constraints = list(constraints)
    if backend == "strict":
        if not z3_available():
            raise RuntimeError(
                "strict envelope validation requires a solver backend; z3-solver unavailable, failing closed"
            )
        return _evaluate_z3(constraints, assignment, equipment_state)
    if backend == "z3":
        if not z3_available():
            raise RuntimeError("z3 backend requested but z3-solver is not installed")
        return _evaluate_z3(constraints, assignment, equipment_state)
    if backend == "python":
        return _evaluate_python(constraints, assignment, equipment_state)
    if backend == "auto":
        if z3_available():
            return _evaluate_z3(constraints, assignment, equipment_state)
        return _evaluate_python(constraints, assignment, equipment_state)
    raise ValueError(f"unknown backend {backend!r}")
