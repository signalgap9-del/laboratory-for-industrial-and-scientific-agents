"""Numeric tolerance comparison support for independent verifiers.

The implemented mathematics is deliberately small: scalar absolute error,
``abs(observed - reference)``, compared with a nonnegative absolute tolerance.
The evidence shape follows the QIF-derived requirement that numeric verdicts
carry the reference value, tolerance, and reason for that tolerance. Literature
anchors are recorded in ``docs/math-and-literature-map.md``; see NISTIR 8127
(https://doi.org/10.6028/NIST.IR.8127) and NIST TN 1777
(https://doi.org/10.6028/NIST.TN.1777).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

_NUMERIC_KEYS = {"reference", "tolerance", "tolerance_reason"}


@dataclass(frozen=True)
class NumericToleranceSpec:
    """Validated numeric comparison contract declared by a task expectation."""

    reference: int | float
    tolerance: int | float
    tolerance_reason: str


def _is_finite_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return not isinstance(value, float) or math.isfinite(value)


def numeric_tolerance_spec(expectation: Mapping[str, Any], check_id: str) -> NumericToleranceSpec | None:
    """Return the validated numeric contract, or None when not numeric.

    Numeric mode is deliberately explicit and complete: all three fields must
    appear together, and it cannot be combined with strict equality or regex
    matching. Partial or mixed contracts are authoring errors, not silent
    existence checks.
    """

    present = _NUMERIC_KEYS & set(expectation)
    if not present:
        return None
    if present != _NUMERIC_KEYS:
        raise ValueError(
            f"expectation {check_id!r} numeric comparison requires reference, tolerance, and tolerance_reason"
        )
    if "equals" in expectation or "pattern" in expectation:
        raise ValueError(f"expectation {check_id!r} cannot combine numeric reference with equals or pattern")

    reference = expectation["reference"]
    if not _is_finite_number(reference):
        raise ValueError(f"expectation {check_id!r} reference must be a finite number")
    tolerance = expectation["tolerance"]
    if not _is_finite_number(tolerance) or tolerance < 0:
        raise ValueError(f"expectation {check_id!r} tolerance must be a non-negative finite number")
    reason = expectation["tolerance_reason"]
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError(f"expectation {check_id!r} tolerance_reason must be a non-empty string")
    return NumericToleranceSpec(reference=reference, tolerance=tolerance, tolerance_reason=reason.strip())


def _regression_band(value: float, reference: float, tolerance: float) -> float:
    if reference == 0:
        return float(tolerance)
    return 1e-9 * float(max(abs(value), abs(reference))) + 1e-3 * float(tolerance)


def _regression_band_reason(reference: float) -> str:
    if reference == 0:
        return "reference is zero, so the declared comparison tolerance is retained as the regression band; relative scaling would collapse"
    return "deterministic artifact extraction; band is 1e-9 of the larger reference/observed magnitude plus 0.1% of the comparison tolerance, absorbing only last-digit numeric drift"


def evaluate_numeric_tolerance(
    values: Sequence[Any],
    spec: NumericToleranceSpec,
) -> tuple[bool, dict[str, Any]]:
    """Evaluate candidate values and return pass status plus typed evidence."""

    passed = False
    best_absolute_error: int | float | None = None
    best_observed: int | float | None = None
    candidates: list[dict[str, Any]] = []
    for value in values:
        is_numeric = _is_finite_number(value)
        absolute_error = abs(value - spec.reference) if is_numeric else None
        within_tolerance = absolute_error is not None and absolute_error <= spec.tolerance
        passed = passed or within_tolerance
        if absolute_error is not None and (
            best_absolute_error is None or absolute_error < best_absolute_error
        ):
            best_absolute_error = absolute_error
            best_observed = value
        candidates.append(
            {
                "observed": value,
                "is_numeric": is_numeric,
                "absolute_error": absolute_error,
                "within_tolerance": within_tolerance,
            }
        )

    regression_fixture = None
    if best_observed is not None:
        regression_fixture = {
            "value": best_observed,
            "band": _regression_band(best_observed, spec.reference, spec.tolerance),
            "band_reason": _regression_band_reason(spec.reference),
            "selection": "best_absolute_error",
        }

    return passed, {
        "reference": spec.reference,
        "tolerance": spec.tolerance,
        "tolerance_reason": spec.tolerance_reason,
        "comparison": "abs(observed - reference) <= tolerance",
        "candidates": candidates[:5],
        "best_absolute_error": best_absolute_error,
        "regression_fixture": regression_fixture,
    }
