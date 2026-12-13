"""Atomic local-filesystem artifact store."""

from __future__ import annotations

import os
import shutil
import stat
import tempfile
from pathlib import Path, PurePosixPath

from ..safety import resolve_inside_workspace
from .base import (
    StorageError,
    StorageKeyError,
    _coerce_bytes_or_path,
    _validate_key,
    _validate_prefix,
)


def _raise_walk_error(error: OSError) -> None:
    raise error


def _is_link_or_reparse_point(path: Path) -> bool:
    """Return whether a path is a symlink or Windows reparse point."""

    if path.is_symlink():
        return True
    if os.name != "nt":
        return False
    try:
        attributes = os.stat(path, follow_symlinks=False).st_file_attributes
    except FileNotFoundError:
        return False
    except AttributeError:
        return False
    return bool(attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)


class LocalArtifactStore:
    """Store artifacts below one local directory using atomic file replacement.

    ``put`` writes a unique temporary file in the target directory, closes it,
    and then uses ``os.replace`` to publish it.  The final key therefore never
    exposes a partially written file.  A crash can leave a temporary file
    behind, but that file is never linked at the requested key.

    Paths are constrained to the portable artifact-key contract.  Existing
    symlink components below the root are rejected rather than followed so a
    key cannot escape its declared store root.
    """

    def __init__(self, root: str | os.PathLike[str]) -> None:
        root_path = Path(root).expanduser()
        try:
            root_path.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise StorageError(f"could not create artifact store root {root_path}: {exc}") from exc
        if not root_path.is_dir():
            raise StorageError(f"artifact store root {root_path} is not a directory")
        self.root = root_path.resolve(strict=True)

    def _path(self, key: str) -> Path:
        rel = _validate_key(key)
        resolved = resolve_inside_workspace(self.root, rel, error_type=StorageKeyError)
        current = self.root
        for part in PurePosixPath(rel).parts:
            current = current / part
            if _is_link_or_reparse_point(current):
                raise StorageKeyError(f"path {rel!r} traverses a symlink or reparse point")
        return resolved

    def put(self, key: str, data: bytes | str | os.PathLike[str]) -> None:
        payload = _coerce_bytes_or_path(data)
        target = self._path(key)
        target.parent.mkdir(parents=True, exist_ok=True)

        temp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                delete=False,
                dir=target.parent,
                prefix=".lisa-storage-",
                suffix=".tmp",
            ) as handle:
                temp_path = Path(handle.name)
                if isinstance(payload, bytes):
                    handle.write(payload)
                else:
                    with open(payload, "rb") as source:
                        shutil.copyfileobj(source, handle)
            os.replace(temp_path, target)
            temp_path = None
        finally:
            if temp_path is not None:
                try:
                    temp_path.unlink()
                except FileNotFoundError:
                    pass

    def get(self, key: str) -> bytes:
        target = self._path(key)
        try:
            return target.read_bytes()
        except FileNotFoundError as exc:
            raise KeyError(key) from exc

    def exists(self, key: str) -> bool:
        target = self._path(key)
        return target.is_file() and not target.is_symlink()

    def list(self, prefix: str = "") -> list[str]:
        validated_prefix = _validate_prefix(prefix)
        entries: list[str] = []
        for dirpath_text, dirnames, filenames in os.walk(
            self.root,
            topdown=True,
            onerror=_raise_walk_error,
            followlinks=False,
        ):
            dirpath = Path(dirpath_text)
            dirnames.sort()
            filenames.sort()
            for name in dirnames:
                path = dirpath / name
                if _is_link_or_reparse_point(path):
                    rel = path.relative_to(self.root).as_posix()
                    raise StorageError(f"artifact store path {rel!r} is a symlink or reparse point")
            for name in filenames:
                path = dirpath / name
                rel = path.relative_to(self.root).as_posix()
                if _is_link_or_reparse_point(path):
                    raise StorageError(f"artifact store path {rel!r} is a symlink or reparse point")
                if not path.is_file():
                    raise StorageError(f"artifact store path {rel!r} is not a regular file")
                if rel.startswith(validated_prefix):
                    entries.append(rel)
        return sorted(entries)

    def delete(self, key: str) -> None:
        target = self._path(key)
        target.unlink(missing_ok=True)

    def uri(self, key: str) -> str:
        return self._path(key).as_uri()
