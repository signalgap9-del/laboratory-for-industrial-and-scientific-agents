from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import jsonschema
import pytest

from practicum.models import TaskSpec
from practicum.task import load_task
from practicum.verifiers.dockerfile import (
    dockerfile_structural_checks,
    image_uses_latest,
)
from practicum.verifiers.github_actions import (
    load_workflow,
    workflow_structural_checks,
)
from practicum.verifiers.infra import InfrastructureConfigVerifier
from practicum.verifiers.kubernetes import (
    evaluate_kubernetes_expectation,
    load_manifest_documents,
)
from practicum.verifiers.opentofu import (
    evaluate_tofu_expectation,
    lookup_body_path,
    parse_hcl,
)
from practicum.yamlutil import load_yaml_all


def _verification_schema(repo_root: Path) -> dict[str, Any]:
    return json.loads((repo_root / "schemas" / "verification-result.schema.json").read_text(encoding="utf-8"))


def _write_timeout_workflow(workspace: Path, timeout_yaml: str) -> None:
    (workspace / "workflow.yml").write_text(
        "name: ci\n"
        "on:\n"
        "  push:\n"
        "jobs:\n"
        "  test:\n"
        "    runs-on: ubuntu-latest\n"
        f"    timeout-minutes: {timeout_yaml}\n"
        "    steps:\n"
        "      - run: echo ok\n",
        encoding="utf-8",
    )


def _timeout_task(expectation: dict[str, Any]) -> TaskSpec:
    return TaskSpec(
        schema_version="practicum.task/v1alpha1",
        task_id="numeric-timeout-test",
        kind="github-actions",
        title="Numeric timeout test",
        summary="Validate numeric tolerance evidence.",
        input_files=("workflow.yml",),
        goal={},
        expectations=(expectation,),
        max_iterations=1,
        explanation="test fixture\n",
    )


def _numeric_yaml_expectation(**overrides: Any) -> dict[str, Any]:
    expectation: dict[str, Any] = {
        "id": "gha.test-timeout",
        "type": "yaml_value",
        "file": "workflow.yml",
        "path": ["jobs", "test", "timeout-minutes"],
        "reference": 10,
        "tolerance": 1,
        "tolerance_reason": "test tolerance represents an operator-approved one-minute window",
    }
    expectation.update(overrides)
    return expectation


def test_github_actions_on_key_remains_literal() -> None:
    text = "name: ci\non:\n  push:\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo ok\n"
    document, error = load_workflow(text)
    assert error is None
    assert isinstance(document, dict)
    assert "on" in document
    assert True not in document

    checks, _ = workflow_structural_checks(text, "workflow.yml")
    assert all(check.passed for check in checks)


def test_dockerfile_structural_lint_catches_broken_input(fixture_suite: Path) -> None:
    text = (fixture_suite / "dockerfile-latest-no-user" / "input" / "Dockerfile").read_text(encoding="utf-8")
    checks, _instructions = dockerfile_structural_checks(text, "Dockerfile")
    by_id = {check.check_id: check for check in checks}
    assert by_id["structure.dockerfile.parse"].passed
    assert not by_id["lint.dockerfile.no_latest_base_image"].passed
    assert not by_id["lint.dockerfile.nonroot_user"].passed
    assert image_uses_latest("python")
    assert image_uses_latest("python:latest")
    assert not image_uses_latest("python:3.12-slim")
    assert not image_uses_latest("scratch")


def test_kubernetes_service_selector_relational_check() -> None:
    text = """---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: app
spec:
  template:
    metadata:
      labels:
        app: right
    spec:
      containers:
        - name: app
          image: example/app:1
---
apiVersion: v1
kind: Service
metadata:
  name: app
spec:
  selector:
    app: wrong
"""
    documents, error = load_manifest_documents(text)
    assert error is None
    result = evaluate_kubernetes_expectation(
        {"id": "test.selector", "type": "k8s_service_selector_matches"}, documents
    )
    assert not result.passed


def test_opentofu_parser_supports_nested_required_provider_shape() -> None:
    body = parse_hcl(
        '''terraform {
  required_version = ">= 1.6.0"
  required_providers {
    aws = {
      source = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}
'''
    )
    terraform = body.blocks[0]
    assert lookup_body_path(terraform.body, ["required_version"]) == ">= 1.6.0"
    assert lookup_body_path(terraform.body, ["required_providers", "aws", "version"]) == ">= 5.0"


def test_independent_verifier_flags_original_broken_fixture(fixture_suite: Path) -> None:
    task = load_task(fixture_suite / "k8s-service-selector-mismatch")
    result = InfrastructureConfigVerifier().verify(task, fixture_suite / "k8s-service-selector-mismatch" / "input")
    assert result.completed
    assert not result.passed
    assert result.passed_count > 0
    assert any(check.check_id == "k8s.service-selector-matches-workload" and not check.passed for check in result.checks)


def test_invalid_yaml_is_normalized_to_value_error() -> None:
    with pytest.raises(ValueError, match="invalid YAML"):
        load_yaml_all("root: [unclosed\n")



def test_invalid_workflow_yaml_is_structural_failure_not_exception() -> None:
    document, error = load_workflow("root: [unclosed\n")
    assert document is None
    assert error is not None
    assert "invalid YAML" in error


def test_invalid_kubernetes_yaml_is_structural_failure_not_exception() -> None:
    documents, error = load_manifest_documents("root: [unclosed\n")
    assert documents == []
    assert error is not None
    assert "invalid YAML" in error


def test_verification_schema_defines_numeric_comparison_evidence(repo_root: Path) -> None:
    schema = _verification_schema(repo_root)
    numeric_schema = schema["$defs"]["numericComparison"]
    assert {
        "reference",
        "tolerance",
        "tolerance_reason",
        "comparison",
        "candidates",
        "best_absolute_error",
        "regression_fixture",
    } <= set(numeric_schema["required"])


def test_numeric_yaml_expectation_emits_reference_tolerance_reason(repo_root: Path, tmp_path: Path) -> None:
    _write_timeout_workflow(tmp_path, "11")
    task = _timeout_task(_numeric_yaml_expectation())
    result = InfrastructureConfigVerifier().verify(task, tmp_path)
    check = next(item for item in result.checks if item.check_id == "gha.test-timeout")

    assert check.passed
    numeric = check.evidence["numeric_comparison"]
    assert numeric["reference"] == 10
    assert numeric["tolerance"] == 1
    assert numeric["tolerance_reason"] == "test tolerance represents an operator-approved one-minute window"
    assert numeric["comparison"] == "abs(observed - reference) <= tolerance"
    assert numeric["best_absolute_error"] == 1
    assert numeric["candidates"] == [
        {
            "observed": 11,
            "is_numeric": True,
            "absolute_error": 1,
            "within_tolerance": True,
        }
    ]
    fixture = numeric["regression_fixture"]
    assert fixture["value"] == 11
    assert fixture["band"] == pytest.approx(1e-9 * 11 + 1e-3 * 1)
    assert fixture["selection"] == "best_absolute_error"
    assert "last-digit" in fixture["band_reason"]
    jsonschema.validate(result.to_dict(), _verification_schema(repo_root))


def test_numeric_yaml_expectation_fails_outside_tolerance(tmp_path: Path) -> None:
    _write_timeout_workflow(tmp_path, "12")
    task = _timeout_task(_numeric_yaml_expectation())
    result = InfrastructureConfigVerifier().verify(task, tmp_path)
    check = next(item for item in result.checks if item.check_id == "gha.test-timeout")

    assert not check.passed
    numeric = check.evidence["numeric_comparison"]
    assert numeric["best_absolute_error"] == 2
    assert numeric["candidates"][0]["within_tolerance"] is False


def test_numeric_yaml_expectation_fails_nonnumeric_observed_value(tmp_path: Path) -> None:
    _write_timeout_workflow(tmp_path, "ten")
    task = _timeout_task(_numeric_yaml_expectation())
    result = InfrastructureConfigVerifier().verify(task, tmp_path)
    check = next(item for item in result.checks if item.check_id == "gha.test-timeout")

    assert not check.passed
    candidate = check.evidence["numeric_comparison"]["candidates"][0]
    assert candidate["observed"] == "ten"
    assert candidate["is_numeric"] is False
    assert candidate["absolute_error"] is None
    assert candidate["within_tolerance"] is False


def test_numeric_yaml_expectation_requires_complete_tolerance_contract(tmp_path: Path) -> None:
    _write_timeout_workflow(tmp_path, "10")
    expectation = _numeric_yaml_expectation()
    del expectation["tolerance_reason"]
    task = _timeout_task(expectation)

    with pytest.raises(ValueError, match="reference, tolerance, and tolerance_reason"):
        InfrastructureConfigVerifier().verify(task, tmp_path)


@pytest.mark.parametrize(
    ("overrides", "match"),
    [
        ({"reference": True}, "reference must be a finite number"),
        ({"tolerance": -1}, "tolerance must be a non-negative finite number"),
        ({"equals": 10}, "cannot combine numeric reference with equals or pattern"),
    ],
)
def test_numeric_yaml_expectation_rejects_invalid_contracts(
    tmp_path: Path,
    overrides: dict[str, Any],
    match: str,
) -> None:
    _write_timeout_workflow(tmp_path, "10")
    task = _timeout_task(_numeric_yaml_expectation(**overrides))

    with pytest.raises(ValueError, match=match):
        InfrastructureConfigVerifier().verify(task, tmp_path)


def test_numeric_zero_tolerance_compares_numeric_value_not_yaml_type(tmp_path: Path) -> None:
    _write_timeout_workflow(tmp_path, "10.0")
    task = _timeout_task(_numeric_yaml_expectation(tolerance=0))
    result = InfrastructureConfigVerifier().verify(task, tmp_path)
    check = next(item for item in result.checks if item.check_id == "gha.test-timeout")

    assert check.passed
    assert check.evidence["numeric_comparison"]["candidates"][0]["absolute_error"] == 0


def test_numeric_zero_reference_uses_tolerance_as_regression_band(tmp_path: Path) -> None:
    _write_timeout_workflow(tmp_path, "0.2")
    task = _timeout_task(
        _numeric_yaml_expectation(
            reference=0,
            tolerance=0.5,
            tolerance_reason="test zero-reference boundary uses the declared tolerance as the regression band",
        )
    )
    result = InfrastructureConfigVerifier().verify(task, tmp_path)
    check = next(item for item in result.checks if item.check_id == "gha.test-timeout")

    assert check.passed
    fixture = check.evidence["numeric_comparison"]["regression_fixture"]
    assert fixture["value"] == 0.2
    assert fixture["band"] == 0.5


def test_numeric_fixture_expectation_uses_explicit_zero_tolerance(fixture_suite: Path) -> None:
    task = load_task(fixture_suite / "gha-missing-timeout-permissions")
    timeout_expectation = next(item for item in task.expectations if item["id"] == "gha.test-timeout")
    assert timeout_expectation["reference"] == 10
    assert timeout_expectation["tolerance"] == 0
    assert timeout_expectation["tolerance_reason"].strip()

    result = InfrastructureConfigVerifier().verify(task, fixture_suite / "gha-missing-timeout-permissions" / "input")
    check = next(item for item in result.checks if item.check_id == "gha.test-timeout")
    assert not check.passed
    numeric = check.evidence["numeric_comparison"]
    assert numeric["reference"] == 10
    assert numeric["tolerance"] == 0
    assert numeric["tolerance_reason"] == timeout_expectation["tolerance_reason"]
    assert numeric["candidates"] == []
    assert numeric["best_absolute_error"] is None
    assert numeric["regression_fixture"] is None


def test_numeric_kubernetes_expectation_emits_numeric_evidence() -> None:
    result = evaluate_kubernetes_expectation(
        {
            "id": "k8s.replicas",
            "type": "k8s_value",
            "kind": "Deployment",
            "path": ["spec", "replicas"],
            "reference": 3,
            "tolerance": 0,
            "tolerance_reason": "replica count is an exact availability policy value",
        },
        [{"kind": "Deployment", "spec": {"replicas": 3}}],
    )

    assert result.passed
    numeric = result.evidence["numeric_comparison"]
    assert numeric["reference"] == 3
    assert numeric["tolerance"] == 0
    assert numeric["candidates"][0]["absolute_error"] == 0


def test_numeric_tofu_expectation_emits_numeric_evidence() -> None:
    body = parse_hcl(
        '''resource "aws_security_group" "web" {
  ingress {
    from_port = 22
  }
}
'''
    )
    result = evaluate_tofu_expectation(
        {
            "id": "tofu.ssh-port",
            "type": "tofu_value",
            "block_type": "resource",
            "labels": ["aws_security_group", "web"],
            "path": ["ingress", "from_port"],
            "reference": 22,
            "tolerance": 0,
            "tolerance_reason": "SSH port is an exact network policy value",
        },
        body,
    )

    assert result.passed
    numeric = result.evidence["numeric_comparison"]
    assert numeric["reference"] == 22
    assert numeric["tolerance"] == 0
    assert numeric["candidates"][0]["absolute_error"] == 0
