"""Replicate sealed evidence bundles to portable artifact storage.

Bundles are immutable once sealed: replication copies the directory tree
under a key prefix derived from the bundle name. Local writes remain the
transaction mechanism; object storage is the distribution/backup layer.
"""

from __future__ import annotations

from pathlib import Path

from .storage import ArtifactStore, open_store


def sync_bundle(bundle_dir: Path, store: ArtifactStore, *, prefix: str = "") -> dict:
    """Copy every file in ``bundle_dir`` into ``store`` and return a manifest.

    Keys are ``<prefix><bundle-dir-name>/<relative-posix-path>``. The store
    must already be opened by the caller's scheme; path-safety inside the
    bundle is enforced by rejecting symlinks and non-file entries.
    """
    bundle_dir = Path(bundle_dir)
    if not bundle_dir.is_dir():
        raise ValueError(f"bundle directory does not exist: {bundle_dir}")
    evidence = bundle_dir / "evidence.json"
    if not evidence.is_file():
        raise ValueError(f"not an evidence bundle (missing evidence.json): {bundle_dir}")

    if prefix and not prefix.endswith("/"):
        prefix = prefix + "/"
    root_key = f"{prefix}{bundle_dir.name}"

    files: list[dict] = []
    total_bytes = 0
    for path in sorted(bundle_dir.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"refusing to sync symlinked artifact: {path}")
        if not path.is_file():
            continue
        rel = path.relative_to(bundle_dir).as_posix()
        data = path.read_bytes()
        key = f"{root_key}/{rel}"
        store.put(key, data)
        files.append({"key": key, "bytes": len(data)})
        total_bytes += len(data)

    return {
        "bundle": str(bundle_dir),
        "root_key": root_key,
        "file_count": len(files),
        "total_bytes": total_bytes,
        "files": files,
    }


def sync_bundle_to_uri(bundle_dir: Path, store_uri: str, *, prefix: str = "") -> dict:
    """Open ``store_uri`` and replicate the bundle; returns manifest plus URI."""
    store = open_store(store_uri)
    manifest = sync_bundle(bundle_dir, store, prefix=prefix)
    manifest["store_uri"] = store_uri.split("?")[0]
    return manifest
