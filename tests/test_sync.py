"""CLI sync verb: sealed-bundle replication to artifact stores."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from lisa.storage import open_store
from lisa.sync import sync_bundle, sync_bundle_to_uri


def _make_bundle(tmp_path: Path) -> Path:
    bundle = tmp_path / "task-20261213T000000Z-deadbeef"
    (bundle / "artifacts").mkdir(parents=True)
    (bundle / "evidence.json").write_text('{"schema_version":"lisa.evidence/v1alpha1"}', encoding="utf-8")
    (bundle / "artifacts" / "final.patch").write_text("--- a/x\n+++ b/x\n", encoding="utf-8")
    return bundle


def test_sync_bundle_replicates_tree(tmp_path: Path) -> None:
    bundle = _make_bundle(tmp_path)
    dest = tmp_path / "store"
    manifest = sync_bundle_to_uri(bundle, str(dest))
    assert manifest["file_count"] == 2
    assert manifest["total_bytes"] > 0
    stored = sorted(p.as_posix() for p in dest.rglob("*") if p.is_file())
    assert any("evidence.json" in key for key in stored)
    assert any("final.patch" in key for key in stored)


def test_sync_rejects_missing_evidence(tmp_path: Path) -> None:
    bogus = tmp_path / "not-a-bundle"
    bogus.mkdir()
    with pytest.raises(ValueError, match="evidence.json"):
        sync_bundle_to_uri(bogus, str(tmp_path / "store"))


def test_sync_rejects_symlinks(tmp_path: Path) -> None:
    bundle = _make_bundle(tmp_path)
    target = tmp_path / "outside.txt"
    target.write_text("secret", encoding="utf-8")
    link = bundle / "linked.txt"
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("symlink creation unavailable")
    store = open_store(str(tmp_path / "store"))
    with pytest.raises(ValueError, match="symlink"):
        sync_bundle(bundle, store)


def test_cli_sync_json_envelope(tmp_path: Path) -> None:
    bundle = _make_bundle(tmp_path)
    dest = tmp_path / "store"
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}
    proc = subprocess.run(
        [sys.executable, "-m", "lisa", "sync", "--bundle", str(bundle), "--store", str(dest), "--format", "json"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    envelope = json.loads(proc.stdout)
    assert envelope["schema_version"] == "lisa.cli-result/v1alpha1"
    assert envelope["command"] == "sync"
    assert envelope["ok"] is True
    assert envelope["result"]["file_count"] == 2
