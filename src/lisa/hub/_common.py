"""Internal helpers for the optional Hugging Face Hub integration."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from pathlib import Path, PurePosixPath
from typing import Any

from lisa.hashing import hash_manifest, sha256_file

HUB_INSTALL_HINT = (
    "Hugging Face Hub integration requires the optional 'huggingface_hub' package. "
    "Install it with: pip install lisa[hub]"
)
PULL_MANIFEST_SCHEMA_VERSION = "lisa.hub-pull-manifest/v1alpha1"

_REPO_ID_RE = re.compile(r"(\b[\w\-.]{1,96}\b/)?\b[\w\-.]{1,96}\b", flags=re.ASCII)
_COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")


class HubDependencyError(ImportError):
    """The optional Hugging Face Hub dependency is not installed."""


def require_huggingface_hub() -> Any:
    """Import ``huggingface_hub`` lazily and raise an actionable install hint."""

    try:
        import huggingface_hub
    except ModuleNotFoundError as exc:
        if exc.name == "huggingface_hub":
            raise HubDependencyError(HUB_INSTALL_HINT) from exc
        raise
    return huggingface_hub


def validate_repo_id(repo_id: Any) -> str:
    """Validate the Hub repo-id shape without contacting the Hub."""

    if not isinstance(repo_id, str) or not repo_id.strip():
        raise ValueError("repo_id must be a non-empty string")
    if repo_id != repo_id.strip():
        raise ValueError("repo_id must not contain leading or trailing whitespace")
    parts = repo_id.split("/")
    if len(parts) not in {1, 2} or any(not part for part in parts):
        raise ValueError("repo_id must be 'repo_name' or 'namespace/repo_name'")
    if _REPO_ID_RE.fullmatch(repo_id) is None:
        raise ValueError(
            "repo_id parts may contain only ASCII letters, digits, '.', '_', and '-'; "
            "each part is at most 96 characters and must not start or end with '-' or '.'"
        )
    if "--" in repo_id or ".." in repo_id:
        raise ValueError("repo_id must not contain '--' or '..'")
    if repo_id.endswith(".git"):
        raise ValueError("repo_id must not end with '.git'")
    return repo_id


def validate_revision(revision: str | None) -> str | None:
    if revision is not None and (not isinstance(revision, str) or not revision.strip()):
        raise ValueError("revision must be a non-empty string when provided")
    return revision


def validate_destination(dest: str | os.PathLike[str]) -> Path:
    """Return a destination path suitable for a snapshot download."""

    if isinstance(dest, str) and not dest.strip():
        raise ValueError("dest must not be empty")
    path = Path(dest)
    if path.is_symlink():
        raise ValueError(f"snapshot destination {path} must not be a symlink")
    if path.exists() and not path.is_dir():
        raise ValueError(f"snapshot destination {path} exists and is not a directory")
    return path


def _is_hub_cache_metadata(rel: str) -> bool:
    return rel == ".cache/huggingface" or rel.startswith(".cache/huggingface/")


def _scan_payload_files(root: Path) -> list[str]:
    """Scan snapshot payload files, excluding huggingface_hub local metadata."""

    if root.is_symlink():
        raise ValueError(f"snapshot directory {root} must not be a symlink")
    if not root.is_dir():
        raise ValueError(f"snapshot directory {root} does not exist or is not a directory")
    files: list[str] = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if _is_hub_cache_metadata(rel):
            continue
        if path.is_symlink():
            raise ValueError(f"snapshot payload contains symlink {rel!r}, which is not supported")
        if path.is_file():
            files.append(rel)
        elif not path.is_dir():
            raise ValueError(f"snapshot payload contains non-regular file {rel!r}")
    return files


def _info_sha(info: Any) -> str | None:
    sha = getattr(info, "sha", None)
    if sha is None and isinstance(info, Mapping):
        sha = info.get("sha")
    return sha if isinstance(sha, str) else None


def _resolve_pinned_revision(hub: Any, *, repo_id: str, repo_type: str, revision: str | None) -> str:
    """Resolve any floating or implicit ref to the immutable commit SHA it names."""

    if revision is not None and _COMMIT_SHA_RE.fullmatch(revision):
        return revision
    info_name = "model_info" if repo_type == "model" else "dataset_info"
    info_fn = getattr(hub, info_name, None)
    if info_fn is None:
        raise RuntimeError(f"huggingface_hub does not provide {info_name}, which is required to pin revisions")
    info = info_fn(repo_id=repo_id, revision=revision)
    sha = _info_sha(info)
    if sha is None or _COMMIT_SHA_RE.fullmatch(sha) is None:
        raise RuntimeError(f"huggingface_hub {info_name} did not return an immutable commit SHA")
    return sha


def download_snapshot(
    *,
    repo_id: str,
    dest: str | os.PathLike[str],
    revision: str | None,
    repo_type: str,
) -> tuple[Path, str]:
    """Download one pinned Hub snapshot into a caller-selected directory."""

    hub = require_huggingface_hub()
    repo_id = validate_repo_id(repo_id)
    revision = validate_revision(revision)
    destination = validate_destination(dest)
    pinned_revision = _resolve_pinned_revision(hub, repo_id=repo_id, repo_type=repo_type, revision=revision)
    snapshot_path = hub.snapshot_download(
        repo_id=repo_id,
        repo_type=repo_type,
        revision=pinned_revision,
        local_dir=str(destination),
    )
    if not isinstance(snapshot_path, (str, os.PathLike)):
        raise TypeError("huggingface_hub.snapshot_download did not return a local path")
    return Path(snapshot_path), pinned_revision


def snapshot_manifest(
    snapshot_path: Path,
    *,
    repo_id: str,
    repo_type: str,
    revision: str,
    requested_revision: str | None,
) -> dict[str, Any]:
    """Hash the payload files in a downloaded snapshot."""

    entries: list[dict[str, Any]] = []
    for rel in _scan_payload_files(snapshot_path):
        path = snapshot_path.joinpath(*PurePosixPath(rel).parts)
        entries.append(
            {
                "path": rel,
                "sha256": sha256_file(path),
                "size_bytes": path.stat().st_size,
            }
        )
    files = {
        entry["path"]: {
            "sha256": entry["sha256"],
            "size_bytes": entry["size_bytes"],
        }
        for entry in entries
    }
    return {
        "schema_version": PULL_MANIFEST_SCHEMA_VERSION,
        "repo_id": repo_id,
        "repo_type": repo_type,
        "revision": revision,
        "requested_revision": requested_revision,
        "pinned_revision": revision,
        "revision_pinned": True,
        "local_dir": str(snapshot_path),
        "file_count": len(entries),
        "total_bytes": sum(entry["size_bytes"] for entry in entries),
        "fileset_sha256": hash_manifest(entries),
        "files": files,
    }
