"""S3 and S3-compatible artifact storage.

The adapter uses only the small S3 object API surface needed by
``ArtifactStore``.  It therefore works with AWS S3 and with self-hosted
S3-compatible systems such as SeaweedFS and MinIO when ``endpoint_url`` points
at that deployment.  Credentials are deliberately not accepted in URIs or
constructor arguments; use the normal boto3 credential chain or a preconfigured
client.

Google Cloud Storage is covered through its S3-interoperable XML API rather
than a separate adapter: set ``endpoint_url="https://storage.googleapis.com"``
and ``region_name="auto"``, and configure Cloud Storage HMAC credentials in the
boto3 credential chain.  Native google-cloud-storage JSON API features are
outside this minimal artifact contract.
"""

from __future__ import annotations

import io
import os
from typing import Any
from urllib.parse import quote, urlsplit

from .base import (
    StorageDependencyError,
    StorageError,
    _coerce_bytes_or_path,
    _validate_key,
    _validate_namespace_prefix,
    _validate_prefix,
)

_INSTALL_HINT = (
    "S3 artifact storage requires the optional dependency boto3. Install it with "
    "`python -m pip install 'lisa[s3]'` (or `python -m pip install boto3` in a source checkout)."
)
_BUCKET_FORBIDDEN_CHARS = set('/\\@:?#[]')
_ADDRESSING_STYLES = {"auto", "path", "virtual"}
_NOT_FOUND_CODES = {"404", "NoSuchKey", "NotFound"}


def _load_boto3() -> Any:
    try:
        import boto3
    except ImportError as exc:
        raise StorageDependencyError(_INSTALL_HINT) from exc
    return boto3


def _validate_bucket(bucket: object) -> str:
    if not isinstance(bucket, str) or not bucket.strip():
        raise ValueError("bucket must be a non-empty string")
    if bucket != bucket.strip():
        raise ValueError("bucket must not have leading or trailing whitespace")
    if any(ord(char) < 32 or char.isspace() or char in _BUCKET_FORBIDDEN_CHARS for char in bucket):
        raise ValueError("bucket contains a character that is not portable in an S3 URI authority")
    return bucket


def _validate_endpoint_url(endpoint_url: str | None) -> str | None:
    if endpoint_url is None:
        return None
    if not isinstance(endpoint_url, str) or not endpoint_url.strip():
        raise ValueError("endpoint_url must be a non-empty HTTP(S) URL")
    if endpoint_url != endpoint_url.strip():
        raise ValueError("endpoint_url must not have leading or trailing whitespace")
    parsed = urlsplit(endpoint_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("endpoint_url must be an absolute HTTP(S) URL")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("endpoint_url must not contain credentials")
    if parsed.query or parsed.fragment:
        raise ValueError("endpoint_url must not contain a query string or fragment")
    return endpoint_url


def _validate_optional_name(value: str | None, parameter: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"{parameter} must be a non-empty string without surrounding whitespace")
    return value


def _is_not_found_error(exc: BaseException) -> bool:
    response = getattr(exc, "response", None)
    if not isinstance(response, dict):
        return False
    error = response.get("Error")
    metadata = response.get("ResponseMetadata")
    code = error.get("Code") if isinstance(error, dict) else None
    status = metadata.get("HTTPStatusCode") if isinstance(metadata, dict) else None
    return status == 404 or str(code) in _NOT_FOUND_CODES


class S3ArtifactStore:
    """Artifact store backed by one bucket namespace.

    ``prefix`` is a slash-terminated namespace inside the bucket; for example,
    prefix ``"lisa"`` stores key ``"run/evidence.json"`` as object
    ``"lisa/run/evidence.json"``.  ``endpoint_url`` selects a self-hosted or
    interoperability endpoint, and ``addressing_style="path"`` is available for
    S3-compatible deployments that do not support virtual-hosted buckets.
    ``client`` is an optional preconfigured boto3-compatible client escape
    hatch; the adapter otherwise creates its own client lazily on first use.

    High-level boto3 uploads may use multipart transport for large artifacts,
    but the object becomes visible under the key only when the upload
    completes.  Failed multipart uploads can leave server-side upload state
    outside the key namespace without exposing a partial object.
    """

    def __init__(
        self,
        bucket: str,
        prefix: str = "",
        *,
        endpoint_url: str | None = None,
        region_name: str | None = None,
        profile_name: str | None = None,
        addressing_style: str | None = None,
        client: Any | None = None,
    ) -> None:
        self.bucket = _validate_bucket(bucket)
        self.prefix = _validate_namespace_prefix(prefix)
        self.endpoint_url = _validate_endpoint_url(endpoint_url)
        self.region_name = _validate_optional_name(region_name, "region_name")
        self.profile_name = _validate_optional_name(profile_name, "profile_name")
        if addressing_style is not None and addressing_style not in _ADDRESSING_STYLES:
            raise ValueError(f"addressing_style must be one of {sorted(_ADDRESSING_STYLES)!r}")
        self.addressing_style = addressing_style
        self._client_obj = client

    def _client(self) -> Any:
        if self._client_obj is not None:
            return self._client_obj
        boto3 = _load_boto3()
        kwargs: dict[str, Any] = {}
        if self.endpoint_url is not None:
            kwargs["endpoint_url"] = self.endpoint_url
        if self.region_name is not None:
            kwargs["region_name"] = self.region_name
        if self.addressing_style is not None:
            try:
                from botocore.config import Config
            except ImportError as exc:
                raise StorageDependencyError(_INSTALL_HINT) from exc
            kwargs["config"] = Config(s3={"addressing_style": self.addressing_style})
        if self.profile_name is not None:
            session = boto3.session.Session(profile_name=self.profile_name)
            self._client_obj = session.client("s3", **kwargs)
        else:
            self._client_obj = boto3.client("s3", **kwargs)
        return self._client_obj

    def _object_key(self, key: str) -> str:
        rel = _validate_key(key)
        return f"{self.prefix}{rel}"

    def put(self, key: str, data: bytes | str | os.PathLike[str]) -> None:
        payload = _coerce_bytes_or_path(data)
        object_key = self._object_key(key)
        client = self._client()
        if isinstance(payload, bytes):
            client.upload_fileobj(io.BytesIO(payload), self.bucket, object_key)
        else:
            with open(payload, "rb") as source:
                client.upload_fileobj(source, self.bucket, object_key)

    def get(self, key: str) -> bytes:
        object_key = self._object_key(key)
        client = self._client()
        try:
            response = client.get_object(Bucket=self.bucket, Key=object_key)
        except Exception as exc:
            if _is_not_found_error(exc):
                raise KeyError(key) from exc
            raise
        body = response.get("Body") if isinstance(response, dict) else None
        read = getattr(body, "read", None)
        if read is None:
            raise StorageError(f"S3 response for key {key!r} did not contain a readable body")
        try:
            data = read()
        finally:
            close = getattr(body, "close", None)
            if close is not None:
                close()
        return bytes(data)

    def exists(self, key: str) -> bool:
        object_key = self._object_key(key)
        client = self._client()
        try:
            client.head_object(Bucket=self.bucket, Key=object_key)
        except Exception as exc:
            if _is_not_found_error(exc):
                return False
            raise
        return True

    def list(self, prefix: str = "") -> list[str]:
        validated_prefix = _validate_prefix(prefix)
        object_prefix = f"{self.prefix}{validated_prefix}"
        client = self._client()
        paginator = client.get_paginator("list_objects_v2")
        entries: list[str] = []
        for page in paginator.paginate(Bucket=self.bucket, Prefix=object_prefix):
            contents = page.get("Contents", []) if isinstance(page, dict) else []
            for item in contents:
                if not isinstance(item, dict):
                    continue
                object_key = item.get("Key")
                if not isinstance(object_key, str) or not object_key.startswith(self.prefix):
                    continue
                rel = object_key[len(self.prefix) :]
                if rel:
                    entries.append(rel)
        return sorted(entries)

    def delete(self, key: str) -> None:
        object_key = self._object_key(key)
        client = self._client()
        try:
            client.delete_object(Bucket=self.bucket, Key=object_key)
        except Exception as exc:
            if not _is_not_found_error(exc):
                raise

    def uri(self, key: str) -> str:
        object_key = self._object_key(key)
        return f"s3://{self.bucket}/{quote(object_key, safe='/')}"
