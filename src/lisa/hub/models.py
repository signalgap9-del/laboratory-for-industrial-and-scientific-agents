"""Hugging Face model helpers for local training and serving workflows."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from ._common import download_snapshot, snapshot_manifest, validate_repo_id


def pull_model(repo_id: str, dest: str | os.PathLike[str], revision: str | None = None) -> dict[str, Any]:
    """Resolve a model ref to a commit SHA, download that pinned snapshot, and hash its files."""

    snapshot_path, pinned_revision = download_snapshot(repo_id=repo_id, dest=dest, revision=revision, repo_type="model")
    return snapshot_manifest(
        snapshot_path,
        repo_id=repo_id,
        repo_type="model",
        revision=pinned_revision,
        requested_revision=revision,
    )


def resolve_model(name_or_path: str | os.PathLike[str]) -> str:
    """Return a local model path unchanged or validate an HF repo id.

    OpenAI-compatible serving and training launchers generally accept either a
    local directory or a Hub repo id.  This helper performs no download and no
    network access; it only preserves an existing filesystem path or validates
    the repo-id shape before a backend consumes it.
    """

    if not isinstance(name_or_path, (str, os.PathLike)):
        raise TypeError("name_or_path must be a string or path")
    if isinstance(name_or_path, str) and not name_or_path.strip():
        raise ValueError("name_or_path must be a non-empty string")
    text = os.fspath(name_or_path)
    if Path(text).exists():
        return text
    return validate_repo_id(text)
