"""Context-bound sensor readings and trace windows.

Design invariant (standards doc section 8): context binding is mandatory.
A sensor value means nothing without equipment path, parameter, unit, and
timestamp — the schema makes uncontextualized data unrepresentable. Process
context (recipe/step/lot/wafer, E40/E90 shape) is present whenever a process
job is active and null only when the tool is genuinely idle.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProcessContext:
    """E40/E90-style process binding: which recipe step ran on which material."""

    recipe_id: str
    step_index: int
    lot_id: str | None = None
    wafer_id: str | None = None

    def __post_init__(self) -> None:
        if not self.recipe_id:
            raise ValueError("recipe_id is mandatory in process context")
        if self.step_index < 0:
            raise ValueError("step_index must be non-negative")


@dataclass(frozen=True)
class SensorReading:
    """One contextualized measurement. All context fields are required."""

    equipment_path: str
    parameter: str
    value: float
    unit: str
    timestamp_s: float
    process: ProcessContext | None = None

    def __post_init__(self) -> None:
        if not self.equipment_path or not self.parameter or not self.unit:
            raise ValueError("equipment_path, parameter, and unit are mandatory")


@dataclass(frozen=True)
class TraceWindow:
    """A time-series segment for one parameter on one node, fully contextualized.

    values are evenly spaced at sampling_rate_hz starting at start_time_s.
    """

    equipment_path: str
    parameter: str
    unit: str
    sampling_rate_hz: float
    start_time_s: float
    values: tuple[float, ...]
    process: ProcessContext | None = None

    def __post_init__(self) -> None:
        if not self.equipment_path or not self.parameter or not self.unit:
            raise ValueError("equipment_path, parameter, and unit are mandatory")
        if self.sampling_rate_hz <= 0:
            raise ValueError("sampling rate must be positive")

    @property
    def duration_s(self) -> float:
        return len(self.values) / self.sampling_rate_hz if self.values else 0.0

    @property
    def end_time_s(self) -> float:
        return self.start_time_s + self.duration_s

    def statistics(self) -> dict:
        if not self.values:
            return {"count": 0}
        n = len(self.values)
        mean = sum(self.values) / n
        var = sum((v - mean) ** 2 for v in self.values) / n
        return {
            "count": n,
            "mean": mean,
            "std": var**0.5,
            "min": min(self.values),
            "max": max(self.values),
            "first": self.values[0],
            "last": self.values[-1],
            "drift": self.values[-1] - self.values[0],
        }
