from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import types
from pathlib import Path

import pytest
import yaml

from lisa.hashing import sha256_file
from lisa.hub import (
    HubDependencyError,
    build_card,
    pull_dataset,
    pull_model,
    push_dataset,
    resolve_model,
    summarize_evidence_bundles,
)
from lisa.loop.spine import canonical_digest

INSTALL_HINT = "pip install lisa[hub]"


def _verification(passed: bool, *, verifier: str = "infra-config-verifier/v0.1", required_checks: int = 2) -> dict:
    passed_checks = required_checks if passed else max(0, required_checks - 1)
    checks = []
    for index in range(required_checks):
        check_passed = index < passed_checks
        checks.append(
            {
                "id": f"check.{index + 1}",
                "passed": check_passed,
                "message": "check passed" if check_passed else "check failed",
                "severity": "error",
                "evidence": {},
            }
        )
    return {
        "verifier": verifier,
        "passed": passed,
        "completed": True,
        "error": None,
        "score": round(passed_checks / required_checks, 6),
        "passed_checks": passed_checks,
        "failed_checks": required_checks - passed_checks,
        "required_checks": required_checks,
        "checks": checks,
    }


def _write_evidence_bundle(
    root: Path,
    bundle_id: str,
    *,
    outcome: str,
    final_passed: bool,
    iteration_passed: list[bool],
    task_id: str = "train-task",
) -> Path:
    bundle = root / bundle_id
    bundle.mkdir(parents=True)
    iteration_rows = []
    for index, passed in enumerate(iteration_passed, start=1):
        iteration_rows.append(
            {
                "iteration": index,
                "duration_ms": 1.0,
                "proposal": None,
                "proposal_error": None,
                "patch_sha256": None,
                "patch_artifact": None,
                "apply_status": "applied",
                "apply_error": None,
                "changed_files": ["Dockerfile"],
                "verification": _verification(passed),
            }
        )
    final = _verification(final_passed)
    evidence = {
        "schema_version": "lisa.evidence/v1alpha1",
        "bundle_id": bundle_id,
        "created_at": "2026-01-01T00:00:00Z",
        "task": {
            "id": task_id,
            "kind": "infra-config",
            "title": "Repair the fixture",
            "summary": "synthetic evidence for offline hub tests",
            "spec": {"schema_version": "lisa.task/v1alpha1", "id": task_id},
        },
        "input": {"sha256": "0" * 64, "source_sha256_after": "0" * 64, "source_unchanged": True, "manifest": []},
        "solver": {
            "provider": "offline-test-provider/v1",
            "max_iterations": len(iteration_passed),
            "iterations_used": len(iteration_passed),
            "provider_received_verifier_expectations": False,
        },
        "iterations": iteration_rows,
        "verification": final,
        "outcome": {
            "status": outcome,
            "reason": "synthetic test outcome",
            "iterations_used": len(iteration_passed),
            "changed_files": ["Dockerfile"],
            "final_fileset_sha256": "1" * 64,
        },
        "artifacts": [],
        "environment": {"python_version": "test", "lisa_version": "0.1.0"},
        "cost": {"model": "placeholder/v1", "currency": "USD", "total_usd": 0.0},
    }
    (bundle / "evidence.json").write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return bundle


def _write_loop_dataset(dataset_dir: Path, evidence_digests: list[str]) -> Path:
    dataset_dir.mkdir(parents=True)
    payload = {
        "schema_version": "lisa.loop-dataset/v1alpha1",
        "provenance": {
            "train_task_ids": ["train-task"],
            "example_count": 2,
            "positive_count": 1,
            "correction_count": 1,
            "duplicate_count": 0,
            "skipped_correction_count": 0,
            "source_trace_digests": ["2" * 64, "3" * 64],
            "source_evidence_digests": sorted(evidence_digests),
        },
        "examples": [
            {
                "schema_version": "lisa.loop-training-example/v1alpha1",
                "example_id": "4" * 64,
                "task_id": "train-task",
                "kind": "positive",
                "prompt": "{\"task_id\":\"train-task\"}",
                "chosen": "--- a/x\n+++ b/x\n@@ -1 +1 @@\n-old\n+new\n",
                "rejected": None,
                "source_trace_digests": ["2" * 64],
                "metadata": {},
            },
            {
                "schema_version": "lisa.loop-training-example/v1alpha1",
                "example_id": "5" * 64,
                "task_id": "train-task",
                "kind": "correction",
                "prompt": "{\"task_id\":\"train-task\"}",
                "chosen": "--- a/x\n+++ b/x\n@@ -1 +1 @@\n-old\n+new\n",
                "rejected": "--- a/x\n+++ b/x\n@@ -1 +1 @@\n-new\n+older\n",
                "source_trace_digests": ["2" * 64, "3" * 64],
                "metadata": {},
            },
        ],
    }
    path = dataset_dir / "dataset.json"
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _write_loop_evidence(dataset_dir: Path) -> Path:
    payload = {
        "schema_version": "lisa.loop-evidence/v1alpha1",
        "mode": "mock",
        "decision": "promoted",
        "base_model": "mock-base/v0",
        "dataset": {},
        "evaluation": {
            "gate": {
                "metric": "pass_at_k",
                "baseline": 0.5,
                "candidate": 0.75,
                "delta": 0.25,
                "min_improvement": 0.0,
                "strict_improvement_required": True,
                "backend_reported_passed": True,
                "passed": True,
            },
            "report": {"details": {"k": 1}},
        },
        "checkpoint": {},
        "serving": {},
        "contamination_guard": {"enforced": True, "granularity": "task_id", "train_eval_overlap": []},
        "digests": {
            "failure_collection": "8" * 64,
            "dataset": "9" * 64,
            "eval_suite": "a" * 64,
            "checkpoint": "b" * 64,
            "eval_report": "c" * 64,
        },
        "artifacts": {},
    }
    path = dataset_dir / "loop-evidence.json"
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _fake_hub(monkeypatch: pytest.MonkeyPatch) -> tuple[types.SimpleNamespace, dict[str, list[dict]]]:
    calls: dict[str, list[dict]] = {
        "create_repo": [],
        "upload_folder": [],
        "snapshot_download": [],
        "model_info": [],
        "dataset_info": [],
    }
    pinned_sha = "0123456789abcdef0123456789abcdef01234567"

    def create_repo(**kwargs):
        calls["create_repo"].append(kwargs)
        return types.SimpleNamespace(url=f"https://huggingface.co/datasets/{kwargs['repo_id']}")

    def upload_folder(**kwargs):
        calls["upload_folder"].append(kwargs)
        return f"https://huggingface.co/datasets/{kwargs['repo_id']}/commit/test-sha"

    def snapshot_download(**kwargs):
        calls["snapshot_download"].append(kwargs)
        root = Path(kwargs["local_dir"])
        root.mkdir(parents=True, exist_ok=True)
        (root / "data").mkdir(exist_ok=True)
        (root / "data" / "train.jsonl").write_text('{"text":"example"}\n', encoding="utf-8")
        cache = root / ".cache" / "huggingface"
        cache.mkdir(parents=True, exist_ok=True)
        (cache / "metadata.json").write_text("{}", encoding="utf-8")
        return str(root)

    def model_info(**kwargs):
        calls["model_info"].append(kwargs)
        return types.SimpleNamespace(sha=pinned_sha)

    def dataset_info(**kwargs):
        calls["dataset_info"].append(kwargs)
        return types.SimpleNamespace(sha=pinned_sha)

    fake = types.SimpleNamespace(
        create_repo=create_repo,
        upload_folder=upload_folder,
        snapshot_download=snapshot_download,
        model_info=model_info,
        dataset_info=dataset_info,
    )
    monkeypatch.setitem(sys.modules, "huggingface_hub", fake)
    return fake, calls


def _frontmatter(card: str) -> dict:
    assert card.startswith("---\n")
    return yaml.safe_load(card.split("---\n", 1)[1].split("\n---\n", 1)[0])


def test_hub_modules_import_without_huggingface_hub(repo_root: Path) -> None:
    script = r"""
import builtins

real_import = builtins.__import__

def blocked_import(name, globals=None, locals=None, fromlist=(), level=0):
    if name == "huggingface_hub" or name.startswith("huggingface_hub."):
        raise ModuleNotFoundError("No module named 'huggingface_hub'", name="huggingface_hub")
    return real_import(name, globals, locals, fromlist, level)

builtins.__import__ = blocked_import
import lisa.hub
import lisa.hub.card
import lisa.hub.datasets
import lisa.hub.models
print("ok")
"""
    env = dict(os.environ)
    env["PYTHONPATH"] = str(repo_root / "src")
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout


def test_pull_and_push_raise_clean_install_hint_when_dependency_is_missing(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setitem(sys.modules, "huggingface_hub", None)
    dataset_dir = tmp_path / "dataset"
    dataset_dir.mkdir()
    (dataset_dir / "dataset.json").write_text("{}", encoding="utf-8")

    for operation in (
        lambda: pull_dataset("org/data", tmp_path / "pull-data"),
        lambda: pull_model("org/model", tmp_path / "pull-model"),
        lambda: push_dataset(dataset_dir, "org/data"),
    ):
        with pytest.raises(HubDependencyError, match=re.escape(INSTALL_HINT)):
            operation()


def test_resolve_model_passes_through_existing_local_path(tmp_path: Path) -> None:
    model_dir = tmp_path / "local-model"
    model_dir.mkdir()

    assert resolve_model(str(model_dir)) == str(model_dir)
    assert resolve_model(model_dir) == str(model_dir)


def test_resolve_model_validates_hub_repo_ids_without_network(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)

    assert resolve_model("org/model") == "org/model"
    assert resolve_model("gpt2") == "gpt2"
    assert resolve_model("org/_model") == "org/_model"
    for invalid in ("datasets/org/model", "not a repo", "org//model", "org/bad--name", "org/model.git", ""):
        with pytest.raises(ValueError):
            resolve_model(invalid)


def test_pull_dataset_snapshot_hashes_payload_and_excludes_hf_cache_metadata(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _fake, calls = _fake_hub(monkeypatch)

    manifest = pull_dataset("org/data", tmp_path / "dataset-snapshot", revision="refs/pr/1")

    call = calls["snapshot_download"][0]
    assert call["repo_id"] == "org/data"
    assert call["repo_type"] == "dataset"
    assert call["revision"] == "0123456789abcdef0123456789abcdef01234567"
    assert calls["dataset_info"] == [{"repo_id": "org/data", "revision": "refs/pr/1"}]
    payload = tmp_path / "dataset-snapshot" / "data" / "train.jsonl"
    assert manifest["schema_version"] == "lisa.hub-pull-manifest/v1alpha1"
    assert manifest["repo_type"] == "dataset"
    assert manifest["requested_revision"] == "refs/pr/1"
    assert manifest["pinned_revision"] == "0123456789abcdef0123456789abcdef01234567"
    assert manifest["revision"] == manifest["pinned_revision"]
    assert manifest["revision_pinned"] is True
    assert manifest["file_count"] == 1
    assert manifest["total_bytes"] == payload.stat().st_size
    assert manifest["files"] == {
        "data/train.jsonl": {"sha256": sha256_file(payload), "size_bytes": payload.stat().st_size}
    }


def test_pull_model_uses_model_repo_type(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    _fake, calls = _fake_hub(monkeypatch)

    manifest = pull_model("org/model", tmp_path / "model-snapshot")

    assert calls["model_info"] == [{"repo_id": "org/model", "revision": None}]
    assert calls["snapshot_download"][0]["repo_type"] == "model"
    assert calls["snapshot_download"][0]["revision"] == "0123456789abcdef0123456789abcdef01234567"
    assert manifest["repo_type"] == "model"
    assert manifest["revision_pinned"] is True
    assert manifest["file_count"] == 1


def test_pull_model_uses_supplied_commit_sha_without_a_floating_ref_lookup(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _fake, calls = _fake_hub(monkeypatch)
    commit_sha = "f" * 40

    manifest = pull_model("org/model", tmp_path / "pinned-model", revision=commit_sha)

    assert calls["model_info"] == []
    assert calls["snapshot_download"][0]["revision"] == commit_sha
    assert manifest["requested_revision"] == commit_sha
    assert manifest["pinned_revision"] == commit_sha


def test_summarize_evidence_bundles_aggregates_oracles_outcomes_and_digests(tmp_path: Path) -> None:
    solved = _write_evidence_bundle(
        tmp_path,
        "bundle-solved",
        outcome="solved",
        final_passed=True,
        iteration_passed=[False, True],
        task_id="task-a",
    )
    partial = _write_evidence_bundle(
        tmp_path,
        "bundle-partial",
        outcome="partially_solved",
        final_passed=False,
        iteration_passed=[False],
        task_id="task-b",
    )

    summary = summarize_evidence_bundles([solved, partial])

    assert summary["schema_version"] == "lisa.hub-evidence-summary/v1alpha1"
    assert summary["evidence_schema_version"] == "lisa.evidence/v1alpha1"
    assert summary["bundle_count"] == 2
    assert summary["task_ids"] == ["task-a", "task-b"]
    assert summary["oracle_types"] == ["infra-config-verifier/v0.1"]
    assert summary["final_verdict_count"] == 2
    assert summary["final_passed_count"] == 1
    assert summary["final_pass_rate"] == 0.5
    assert summary["iteration_verdict_count"] == 3
    assert summary["iteration_passed_count"] == 1
    assert summary["iteration_pass_rate"] == round(1 / 3, 6)
    assert summary["outcome_status_counts"] == {"partially_solved": 1, "solved": 1}
    assert len(summary["source_evidence_digests"]) == 2
    assert all(re.fullmatch(r"[0-9a-f]{64}", digest) for digest in summary["source_evidence_digests"])

    solved_evidence = json.loads((solved / "evidence.json").read_text(encoding="utf-8"))
    assert canonical_digest(solved_evidence) in summary["source_evidence_digests"]
    oracle = summary["oracle_stats"][0]
    assert oracle["final_verdict_count"] == 2
    assert oracle["final_passed_count"] == 1
    assert oracle["iteration_verdict_count"] == 3
    assert oracle["iteration_required_check_count"] == 6
    assert oracle["iteration_passed_check_count"] == 4
    assert oracle["iteration_check_pass_rate"] == round(2 / 3, 6)
    assert all("path" not in bundle for bundle in summary["bundles"])


def test_build_card_embeds_machine_readable_verification_metadata(tmp_path: Path) -> None:
    bundle = _write_evidence_bundle(
        tmp_path,
        "bundle-solved",
        outcome="solved",
        final_passed=True,
        iteration_passed=[False, True],
    )
    summary = summarize_evidence_bundles([bundle])
    stats = {
        "schema_version": "lisa.loop-dataset/v1alpha1",
        "example_count": 2,
        "positive_count": 1,
        "correction_count": 1,
        "train_task_count": 1,
        "dataset_digest": "6" * 64,
        "payload_sha256": "7" * 64,
        "file_count": 1,
        "total_bytes": 128,
    }

    card = build_card(stats, summary, "apache-2.0")
    metadata = _frontmatter(card)

    assert metadata["license"] == "apache-2.0"
    assert metadata["size_categories"] == ["n<1K"]
    verification = metadata["verification"]
    assert verification["schema_version"] == "lisa.hub-verification/v1alpha1"
    assert verification["bundle_count"] == 1
    assert verification["oracle_types"] == ["infra-config-verifier/v0.1"]
    assert verification["final_pass_rate"] == 1.0
    assert verification["iteration_pass_rate"] == 0.5
    assert verification["source_evidence_digests"] == summary["source_evidence_digests"]
    assert verification["evidence_bundles"][0]["evidence_digest"] == summary["source_evidence_digests"][0]
    assert re.fullmatch(r"[0-9a-f]{64}", verification["evidence_bundles"][0]["evidence_file_sha256"])
    assert verification["evidence_bundles"][0]["final_passed"] is True
    assert verification["dataset_digest"] == "6" * 64
    assert verification["reproduction_command"] == "lisa replay <evidence-bundle-directory>"

    assert "## Verification provenance" in card
    assert "| Oracle | Final verdicts passed | Iteration verdicts passed | Iteration required checks passed |" in card
    assert "| infra-config-verifier/v0.1 | 1/1 (100.0%) | 1/2 (50.0%) | 3/4 (75.0%) |" in card
    assert "### Evidence hashes" in card
    assert summary["source_evidence_digests"][0] in card
    assert "```bash\nlisa replay <evidence-bundle-directory>\n```" in card
    assert "## Scope and limitations" in card


def test_push_dataset_generates_card_and_uploads_with_stubbed_hub(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    bundle = _write_evidence_bundle(
        tmp_path,
        "bundle-solved",
        outcome="solved",
        final_passed=True,
        iteration_passed=[False, True],
    )
    summary = summarize_evidence_bundles([bundle])
    dataset_dir = tmp_path / "publish"
    dataset_path = _write_loop_dataset(dataset_dir, summary["source_evidence_digests"])
    _write_loop_evidence(dataset_dir)
    _fake, calls = _fake_hub(monkeypatch)

    result = push_dataset(dataset_dir, "org/verified-data", evidence_bundle_paths=[bundle])

    assert calls["create_repo"] == [
        {"repo_id": "org/verified-data", "repo_type": "dataset", "private": True, "exist_ok": True}
    ]
    assert calls["upload_folder"] == [
        {
            "folder_path": str(dataset_dir),
            "repo_id": "org/verified-data",
            "repo_type": "dataset",
            "commit_message": "Publish LISA verifier-filtered dataset with evidence provenance",
        }
    ]
    card_path = dataset_dir / "README.md"
    assert card_path.is_file()
    card = card_path.read_text(encoding="utf-8")
    metadata = _frontmatter(card)
    assert metadata["license"] == "apache-2.0"
    assert metadata["pretty_name"] == "org/verified-data"
    assert metadata["verification"]["source_evidence_digests"] == summary["source_evidence_digests"]
    assert metadata["verification"]["dataset_digest"] == sha256_file(dataset_path)
    assert metadata["verification"]["pass_k_gate"]["metric"] == "pass_at_k"
    assert metadata["verification"]["pass_k_gate"]["k"] == 1
    assert metadata["verification"]["pass_k_gate"]["candidate"] == 0.75
    assert metadata["verification"]["pass_k_gate"]["passed"] is True
    assert "## Verification provenance" in card
    assert "### Pass^k promotion gate" in card

    assert result["schema_version"] == "lisa.hub-push-result/v1alpha1"
    assert result["repo_url"] == "https://huggingface.co/datasets/org/verified-data"
    assert result["card_generated"] is True
    assert result["verification"]["bundle_count"] == 1
    assert result["dataset"]["example_count"] == 2


def test_push_dataset_rejects_provenance_mismatch_before_mutating_or_uploading(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    bundle = _write_evidence_bundle(
        tmp_path,
        "bundle-solved",
        outcome="solved",
        final_passed=True,
        iteration_passed=[True],
    )
    dataset_dir = tmp_path / "publish-mismatch"
    _write_loop_dataset(dataset_dir, ["0" * 64])
    _fake, calls = _fake_hub(monkeypatch)

    with pytest.raises(ValueError, match="do not match dataset provenance"):
        push_dataset(dataset_dir, "org/verified-data", evidence_bundle_paths=[bundle])

    assert not (dataset_dir / "README.md").exists()
    assert calls["create_repo"] == []
    assert calls["upload_folder"] == []


def test_push_dataset_without_evidence_does_not_generate_card(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    dataset_dir = tmp_path / "plain"
    dataset_dir.mkdir()
    (dataset_dir / "rows.jsonl").write_text('{"text":"row"}\n', encoding="utf-8")
    _fake, calls = _fake_hub(monkeypatch)

    result = push_dataset(dataset_dir, "org/plain-data")

    assert result["card_generated"] is False
    assert result["verification"] is None
    assert not (dataset_dir / "README.md").exists()
    assert len(calls["upload_folder"]) == 1
