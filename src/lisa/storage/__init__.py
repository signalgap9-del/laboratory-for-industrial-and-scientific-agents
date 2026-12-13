"""Portable artifact-storage adapters and URI factory."""

from __future__ import annotations

import os
import re
from urllib.parse import SplitResult, parse_qsl, unquote, urlsplit
from urllib.request import url2pathname

from .base import ArtifactStore, StorageDependencyError, StorageError, StorageKeyError
from .local import LocalArtifactStore
from .s3 import S3ArtifactStore

_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
_S3_URI_OPTIONS = {"endpoint_url", "region_name", "profile_name", "addressing_style"}

__all__ = [
    "ArtifactStore",
    "LocalArtifactStore",
    "S3ArtifactStore",
    "StorageDependencyError",
    "StorageError",
    "StorageKeyError",
    "open_store",
    "resolve_store",
]


def _query_options(query: str, *, scheme: str, allowed: set[str]) -> dict[str, str]:
    options: dict[str, str] = {}
    for name, value in parse_qsl(query, keep_blank_values=True):
        if name not in allowed:
            expected = ", ".join(sorted(allowed)) or "none"
            raise ValueError(f"unsupported {scheme} artifact store URI option {name!r}; supported options: {expected}")
        if name in options:
            raise ValueError(f"duplicate {scheme} artifact store URI option {name!r}")
        if value == "":
            raise ValueError(f"{scheme} artifact store URI option {name!r} must not be empty")
        options[name] = value
    return options


def _bucket_and_prefix(parsed: SplitResult, *, scheme: str) -> tuple[str, str]:
    if parsed.username is not None or parsed.password is not None:
        raise ValueError(f"{scheme} artifact store URIs must not contain credentials")
    bucket = parsed.netloc
    if not bucket:
        raise ValueError(f"{scheme} artifact store URI requires a bucket: {scheme}://bucket[/prefix]")
    if not parsed.path or parsed.path == "/":
        return bucket, ""
    return bucket, unquote(parsed.path[1:])


def _local_store_from_file_uri(parsed: SplitResult) -> LocalArtifactStore:
    if parsed.query or parsed.fragment:
        raise ValueError("file artifact store URIs must not contain a query string or fragment")
    if parsed.netloc.lower() not in {"", "localhost"}:
        raise ValueError("file artifact store URIs must use an empty or localhost authority")
    if not parsed.path:
        raise ValueError("file artifact store URI requires a path")
    return LocalArtifactStore(url2pathname(parsed.path))


def _looks_like_windows_or_unc_path(value: str) -> bool:
    return bool(_WINDOWS_DRIVE_RE.match(value)) or value.startswith(("\\\\", "//"))


def open_store(uri: str | os.PathLike[str]) -> ArtifactStore:
    """Open an artifact store from a URI or local filesystem path.

    Routing is intentionally small and explicit:

    - a bare local path or ``file:///path`` opens ``LocalArtifactStore``;
    - ``s3://bucket[/prefix]`` opens ``S3ArtifactStore`` for AWS or, with an
      ``endpoint_url`` query option, an S3-compatible deployment.

    S3-compatible URI options are ``endpoint_url``, ``region_name``,
    ``profile_name``, and ``addressing_style`` (``auto``, ``path``, or
    ``virtual``).  For example,
    ``s3://artifacts/lisa?endpoint_url=http%3A%2F%2F127.0.0.1%3A9000&addressing_style=path``
    addresses a path-style MinIO/SeaweedFS endpoint.  Google Cloud Storage uses
    the same route with ``endpoint_url=https%3A%2F%2Fstorage.googleapis.com``
    and normally ``region_name=auto``.  Credentials are never accepted in the
    URI; use the backend's normal credential chain.
    """

    if isinstance(uri, os.PathLike):
        return LocalArtifactStore(uri)
    if not isinstance(uri, str):
        raise TypeError("artifact store reference must be a URI string or filesystem path")
    if not uri.strip():
        raise ValueError("artifact store reference must be a non-empty URI or path")
    if _looks_like_windows_or_unc_path(uri):
        return LocalArtifactStore(uri)

    try:
        parsed = urlsplit(uri)
    except ValueError as exc:
        raise ValueError(f"invalid artifact store URI {uri!r}: {exc}") from exc

    scheme = parsed.scheme.lower()
    if scheme == "":
        return LocalArtifactStore(uri)
    if scheme == "file":
        return _local_store_from_file_uri(parsed)
    if scheme == "s3":
        if parsed.fragment:
            raise ValueError("s3 artifact store URIs must not contain a fragment")
        bucket, prefix = _bucket_and_prefix(parsed, scheme="s3")
        options = _query_options(parsed.query, scheme="s3", allowed=_S3_URI_OPTIONS)
        return S3ArtifactStore(
            bucket,
            prefix=prefix,
            endpoint_url=options.get("endpoint_url"),
            region_name=options.get("region_name"),
            profile_name=options.get("profile_name"),
            addressing_style=options.get("addressing_style"),
        )
    raise ValueError(
        f"unsupported artifact store URI scheme {scheme!r}; expected file://, s3://, or a local filesystem path"
    )


def resolve_store(
    store_uri_or_none: str | os.PathLike[str] | None,
    default_dir: str | os.PathLike[str],
) -> ArtifactStore:
    """Resolve an optional CLI/store override to an artifact store.

    CLI commands can pass ``args.store`` directly.  When it is ``None`` the
    local default directory is opened; otherwise the supplied URI is routed by
    ``open_store``.  Keeping this decision in one helper prevents a bare local
    path from being mistaken for an object-store URI.
    """

    if store_uri_or_none is None:
        return open_store(default_dir)
    return open_store(store_uri_or_none)
