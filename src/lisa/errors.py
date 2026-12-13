"""Exception hierarchy for LISA."""

from __future__ import annotations


class LISAError(Exception):
    """Base class for expected, user-actionable LISA errors."""


class TaskValidationError(LISAError, ValueError):
    """A task fixture does not satisfy the task schema or filesystem contract."""


class ProviderError(LISAError):
    """A solver provider could not produce a usable proposal."""


class PatchError(LISAError, ValueError):
    """Base class for patch parsing and application failures."""


class PatchSyntaxError(PatchError):
    """A unified diff is malformed or uses an unsupported patch feature."""


class PatchSafetyError(PatchError):
    """A patch attempts to cross the workspace safety boundary."""


class PatchApplyError(PatchError):
    """A syntactically valid patch does not apply to the isolated workspace."""


class EvidenceError(LISAError, ValueError):
    """An evidence bundle is malformed or internally inconsistent."""


class ReplayError(LISAError):
    """An evidence bundle cannot be replayed."""


class LoopContaminationError(LISAError, ValueError):
    """Training and evaluation data overlap at task granularity."""
