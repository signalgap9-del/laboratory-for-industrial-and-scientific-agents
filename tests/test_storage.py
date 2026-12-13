from __future__ import annotations

import io
import sys
from pathlib import Path

import pytest

import lisa.storage as storage_module
from lisa.storage import (
    LocalArtifactStore,
    S3ArtifactStore,
    StorageDependencyError,
    StorageKeyError,
    open_store,
    resolve_store,
)


def test_local_store_bytes_roundtrip_list_and_delete(tmp_path: Path) -> None:
    store = LocalArtifactStore(tmp_path / "store")

    store.put("runs/run-1/evidence.json", b"{}\n")
    store.put("runs/run-1/artifacts/input.txt", b"input\n")
    store.put("datasets/data.json", b"data\n")

    assert store.get("runs/run-1/evidence.json") == b"{}\n"
    assert store.exists("runs/run-1/evidence.json") is True
    assert store.exists("missing.json") is False
    assert store.list() == [
        "datasets/data.json",
        "runs/run-1/artifacts/input.txt",
        "runs/run-1/evidence.json",
    ]
    assert store.list("runs/") == [
        "runs/run-1/artifacts/input.txt",
        "runs/run-1/evidence.json",
    ]
    assert store.list("runs/run-1/e") == ["runs/run-1/evidence.json"]
    assert store.uri("runs/run-1/evidence.json").startswith("file:///")

    store.delete("datasets/data.json")
    assert store.exists("datasets/data.json") is False
    with pytest.raises(KeyError):
        store.get("datasets/data.json")
    store.delete("datasets/data.json")

    store.put("runs/run-1/evidence.json", b"replacement\n")
    assert store.get("runs/run-1/evidence.json") == b"replacement\n"
    assert not list((tmp_path / "store").rglob("*.tmp"))


def test_local_store_put_from_path_preserves_bytes(tmp_path: Path) -> None:
    source = tmp_path / "source.bin"
    payload = bytes(range(256))
    source.write_bytes(payload)
    store = LocalArtifactStore(tmp_path / "store")

    store.put("models/model.bin", source)

    assert store.get("models/model.bin") == payload
    assert source.read_bytes() == payload


def test_local_store_rejects_ambiguous_payload_type_before_writing(tmp_path: Path) -> None:
    store = LocalArtifactStore(tmp_path / "store")

    with pytest.raises(TypeError, match="bytes or a filesystem path"):
        store.put("models/model.bin", object())  # type: ignore[arg-type]

    assert store.list() == []


def test_local_store_rejects_symlink_escape_when_platform_allows_symlinks(tmp_path: Path) -> None:
    outside = tmp_path / "outside.txt"
    outside.write_bytes(b"outside")
    store = LocalArtifactStore(tmp_path / "store")
    link = tmp_path / "store" / "linked.txt"
    try:
        link.symlink_to(outside)
    except (NotImplementedError, OSError) as exc:
        pytest.skip(f"filesystem symlinks are unavailable here: {exc}")

    with pytest.raises(StorageKeyError):
        store.get("linked.txt")
    with pytest.raises(StorageKeyError):
        store.put("linked.txt", b"replacement")

    assert outside.read_bytes() == b"outside"


@pytest.mark.parametrize(
    "key",
    [
        "",
        "../escape.txt",
        "safe/../../escape.txt",
        "/absolute.txt",
        "C:/escape.txt",
        "back\\slash.txt",
        "a//b.txt",
        ".",
        "NUL",
        "file.txt:stream",
    ],
)
def test_local_store_rejects_keys_escaping_or_breaking_portable_contract(tmp_path: Path, key: str) -> None:
    store = LocalArtifactStore(tmp_path / "store")

    with pytest.raises(StorageKeyError):
        store.put(key, b"evil")

    assert not (tmp_path / "escape.txt").exists()
    assert store.list() == []


def test_local_store_rejects_unsafe_list_prefix(tmp_path: Path) -> None:
    store = LocalArtifactStore(tmp_path / "store")

    with pytest.raises(StorageKeyError):
        store.list("../")

    with pytest.raises(StorageKeyError):
        store.exists("a/./b.txt")


def test_factory_routes_bare_path_pathlike_and_file_uri(tmp_path: Path) -> None:
    bare = open_store(str(tmp_path / "bare"))
    pathlike = open_store(tmp_path / "pathlike")
    file_target = tmp_path / "uri store"
    file_uri_store = open_store(file_target.absolute().as_uri())

    assert isinstance(bare, LocalArtifactStore)
    assert isinstance(pathlike, LocalArtifactStore)
    assert isinstance(file_uri_store, LocalArtifactStore)
    assert bare.root == (tmp_path / "bare").resolve()
    assert pathlike.root == (tmp_path / "pathlike").resolve()
    assert file_uri_store.root == file_target.resolve()


def test_factory_treats_windows_drive_path_as_local_before_uri_parsing(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: list[object] = []

    class CaptureLocalStore:
        def __init__(self, root: object) -> None:
            captured.append(root)

    monkeypatch.setattr(storage_module, "LocalArtifactStore", CaptureLocalStore)

    result = open_store("C:\\artifacts\\lisa")

    assert isinstance(result, CaptureLocalStore)
    assert captured == ["C:\\artifacts\\lisa"]


def test_factory_routes_s3_and_self_hosted_endpoint_options() -> None:
    aws = open_store("s3://evidence-bucket/lisa")
    self_hosted = open_store(
        "s3://evidence-bucket/lisa?endpoint_url=http%3A%2F%2F127.0.0.1%3A9000"
        "&region_name=us-east-1&addressing_style=path"
    )

    assert isinstance(aws, S3ArtifactStore)
    assert aws.bucket == "evidence-bucket"
    assert aws.prefix == "lisa/"
    assert aws.endpoint_url is None
    assert isinstance(self_hosted, S3ArtifactStore)
    assert self_hosted.endpoint_url == "http://127.0.0.1:9000"
    assert self_hosted.region_name == "us-east-1"
    assert self_hosted.addressing_style == "path"


def test_factory_rejects_uri_credentials_and_unknown_options() -> None:
    with pytest.raises(ValueError, match="must not contain credentials"):
        open_store("s3://access:secret@evidence-bucket/lisa")

    with pytest.raises(ValueError, match="unsupported s3 artifact store URI option"):
        open_store("s3://evidence-bucket/lisa?access_key_id=not-a-secret-in-tests")

    with pytest.raises(ValueError, match="addressing_style"):
        open_store("s3://evidence-bucket/lisa?addressing_style=invalid")


def test_factory_routes_gcs_through_explicit_s3_interoperability_endpoint() -> None:
    store = open_store(
        "s3://evidence-bucket/lisa?endpoint_url=https%3A%2F%2Fstorage.googleapis.com&region_name=auto"
    )

    assert isinstance(store, S3ArtifactStore)
    assert store.endpoint_url == "https://storage.googleapis.com"
    assert store.region_name == "auto"
    assert store.prefix == "lisa/"


def test_factory_rejects_unknown_scheme_cleanly(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unsupported artifact store URI scheme"):
        open_store("memory://bucket/prefix")

    default = resolve_store(None, tmp_path / "default")
    override = resolve_store("s3://bucket/prefix", tmp_path / "default")
    assert isinstance(default, LocalArtifactStore)
    assert isinstance(override, S3ArtifactStore)


class FakeS3NotFoundError(Exception):
    def __init__(self) -> None:
        super().__init__("not found")
        self.response = {
            "Error": {"Code": "NoSuchKey"},
            "ResponseMetadata": {"HTTPStatusCode": 404},
        }


class FakeS3Client:
    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], bytes] = {}

    def upload_fileobj(self, fileobj, bucket: str, key: str) -> None:
        self.objects[(bucket, key)] = fileobj.read()

    def get_object(self, *, Bucket: str, Key: str) -> dict:
        try:
            return {"Body": io.BytesIO(self.objects[(Bucket, Key)])}
        except KeyError as exc:
            raise FakeS3NotFoundError() from exc

    def head_object(self, *, Bucket: str, Key: str) -> dict:
        if (Bucket, Key) not in self.objects:
            raise FakeS3NotFoundError()
        return {"ContentLength": len(self.objects[(Bucket, Key)])}

    def delete_object(self, *, Bucket: str, Key: str) -> None:
        self.objects.pop((Bucket, Key), None)

    def get_paginator(self, name: str):
        assert name == "list_objects_v2"
        return self

    def paginate(self, *, Bucket: str, Prefix: str) -> list[dict]:
        keys = sorted(key for bucket, key in self.objects if bucket == Bucket and key.startswith(Prefix))
        return [{"Contents": [{"Key": key} for key in keys]}]


def test_s3_store_roundtrip_with_injected_offline_client(tmp_path: Path) -> None:
    client = FakeS3Client()
    store = S3ArtifactStore("evidence-bucket", "lisa", client=client)
    source = tmp_path / "weights.bin"
    source.write_bytes(b"weights")

    store.put("models/model.bin", source)
    store.put("runs/run-1/evidence.json", b"{}\n")
    store.put("runs/run-1/a report.txt", b"report\n")

    assert client.objects[("evidence-bucket", "lisa/models/model.bin")] == b"weights"
    assert store.get("models/model.bin") == b"weights"
    assert store.exists("models/model.bin") is True
    assert store.exists("missing.bin") is False
    with pytest.raises(KeyError):
        store.get("missing.bin")
    assert store.list("runs/") == ["runs/run-1/a report.txt", "runs/run-1/evidence.json"]
    assert store.uri("runs/run-1/a report.txt") == "s3://evidence-bucket/lisa/runs/run-1/a%20report.txt"

    store.delete("models/model.bin")
    store.delete("models/model.bin")
    assert store.exists("models/model.bin") is False


def test_s3_store_imports_without_boto3_and_use_raises_install_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "boto3", None)
    store = S3ArtifactStore("evidence-bucket")

    with pytest.raises(StorageDependencyError, match=r"lisa\[s3\]"):
        store.exists("runs/evidence.json")

    with pytest.raises(StorageDependencyError, match="boto3"):
        store.put("runs/evidence.json", b"{}")
