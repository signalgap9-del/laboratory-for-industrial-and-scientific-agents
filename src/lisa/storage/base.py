"""Portable artifact-store contract shared by local and object-store adapters."""

from __future__ import annotations

import os
from typing import Protocol

from ..errors import LISAError
from ..safety import validate_relative_path


class StorageError(LISAError):
    """Base class for expected, user-actionable artifact-storage errors."""


class StorageKeyError(StorageError, ValueError):
    """An object key or prefix violates the portable key contract."""


class StorageDependencyError(StorageError, ImportError):
    """An optional cloud-storage dependency is not installed."""


class ArtifactStore(Protocol):
    """Small object-storage contract for evidence, datasets, and model artifacts.

    Keys are non-empty POSIX-style relative paths.  Implementations use the
    same conservative path-safety subset as patch application: forward slashes,
    no absolute paths, no empty or ``..`` components, no control bytes, no
    Windows drive/device names, and no Windows-reserved or shell wildcard
    characters.  Keys are machine-generated artifact names, not arbitrary
    object-store strings.

    ``put`` must be atomic at key granularity: readers either observe the
    complete previous object or the complete new object, never a partial
    object.  The local adapter achieves this by writing a temporary file and
    then renaming it over the target; S3 adapters rely on the atomic visibility
    of a completed object PUT/upload.  Concurrent writers to one key are
    last-writer-wins; conditional writes are deliberately outside this minimal
    contract.

    ``get`` raises ``KeyError`` when the key does not exist.  ``delete`` is
    idempotent.  ``list`` returns sorted keys matching a lexical POSIX prefix;
    an empty prefix lists the whole store namespace.
    """

    def put(self, key: str, data: bytes | str | os.PathLike[str]) -> None:
        """Store bytes or the contents of a filesystem path at ``key``."""
        ...

    def get(self, key: str) -> bytes:
        """Return the complete object stored at ``key``."""
        ...

    def exists(self, key: str) -> bool:
        """Return whether a complete object exists at ``key``."""
        ...

    def list(self, prefix: str = "") -> list[str]:
        """Return sorted keys whose POSIX text starts with ``prefix``."""
        ...

    def delete(self, key: str) -> None:
        """Delete ``key`` if present; missing keys are not an error."""
        ...

    def uri(self, key: str) -> str:
        """Return a stable backend URI naming ``key``."""
        ...


def _validate_canonical_path(value: str, *, kind: str) -> str:
    """Validate a portable relative path and reject non-canonical spellings."""

    normalized = validate_relative_path(value, error_type=StorageKeyError)
    if value != normalized:
        raise StorageKeyError(f"{kind} {value!r} is not canonical; use {normalized!r}")
    return normalized


def _validate_key(key: object) -> str:
    if not isinstance(key, str):
        raise StorageKeyError("key must be a string")
    return _validate_canonical_path(key, kind="key")


def _validate_prefix(prefix: object) -> str:
    """Validate a lexical key prefix, allowing one trailing slash."""

    if not isinstance(prefix, str):
        raise StorageKeyError("prefix must be a string")
    if prefix == "":
        return ""
    if prefix.endswith("/"):
        base = prefix[:-1]
        normalized = _validate_canonical_path(base, kind="prefix")
        return f"{normalized}/"
    return _validate_canonical_path(prefix, kind="prefix")


def _validate_namespace_prefix(prefix: object) -> str:
    """Validate a store namespace prefix and normalize it to end in a slash."""

    validated = _validate_prefix(prefix)
    if validated == "" or validated.endswith("/"):
        return validated
    return f"{validated}/"


def _coerce_bytes_or_path(data: object) -> bytes | str | os.PathLike[str]:
    """Return bytes or a path-like object, rejecting ambiguous payload types."""

    if isinstance(data, (bytes, bytearray, memoryview)):
        return bytes(data)
    if isinstance(data, (str, os.PathLike)):
        return data
    raise TypeError("artifact data must be bytes or a filesystem path")
