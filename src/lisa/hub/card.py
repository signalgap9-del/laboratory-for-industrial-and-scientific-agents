"""Pure-stdlib Hugging Face dataset-card generation."""

from __future__ import annotations

import html
import json
import math
import re
from collections.abc import Mapping, Sequence
from typing import Any

VERIFICATION_CARD_SCHEMA_VERSION = "lisa.hub-verification/v1alpha1"
DEFAULT_EVIDENCE_SCHEMA_VERSION = "lisa.evidence/v1alpha1"
DEFAULT_REPRODUCTION_COMMAND = "lisa replay <evidence-bundle-directory>"

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_YAML_PLAIN_KEY_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")


def _require_mapping(value: Any, field_name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise TypeError(f"{field_name} must be a mapping")
    return value


def _first_present(mapping: Mapping[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in mapping:
            return mapping[key]
    return None


def _optional_nonnegative_int(value: Any, field_name: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{field_name} must be a non-negative integer or null")
    return value


def _optional_rate(value: Any, field_name: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{field_name} must be a finite number or null")
    rate = float(value)
    if not 0.0 <= rate <= 1.0:
        raise ValueError(f"{field_name} must be in [0, 1]")
    return rate


def _optional_nonempty_string(value: Any, field_name: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string or null")
    return value


def _optional_digest(value: Any, field_name: str) -> str | None:
    value = _optional_nonempty_string(value, field_name)
    if value is not None and _SHA256_RE.fullmatch(value) is None:
        raise ValueError(f"{field_name} must be a lowercase SHA-256 hex digest")
    return value


def _string_list(value: Any, field_name: str) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str) or not isinstance(value, Sequence):
        raise TypeError(f"{field_name} must be a sequence of strings")
    result = [item for item in value]
    if any(not isinstance(item, str) or not item.strip() for item in result):
        raise ValueError(f"{field_name} must contain only non-empty strings")
    return result


def _digest_list(value: Any, field_name: str) -> list[str]:
    digests = _string_list(value, field_name)
    for digest in digests:
        _optional_digest(digest, field_name)
    return digests


def _integer_field(mapping: Mapping[str, Any], field_name: str, *keys: str) -> int | None:
    return _optional_nonnegative_int(_first_present(mapping, *keys), field_name)


def _rate_field(mapping: Mapping[str, Any], field_name: str, *keys: str) -> float | None:
    return _optional_rate(_first_present(mapping, *keys), field_name)


def _digest_field(mapping: Mapping[str, Any], field_name: str, *keys: str) -> str | None:
    return _optional_digest(_first_present(mapping, *keys), field_name)


def _yaml_key(key: Any) -> str:
    text = str(key)
    if _YAML_PLAIN_KEY_RE.fullmatch(text) and text.lower() not in {"null", "true", "false", "yes", "no", "on", "off"}:
        return text
    return json.dumps(text, ensure_ascii=False)


def _is_yaml_scalar(value: Any) -> bool:
    return value is None or isinstance(value, (str, bool, int, float))


def _yaml_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("YAML metadata cannot contain non-finite numbers")
        return json.dumps(value, allow_nan=False)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    raise TypeError(f"unsupported YAML scalar type {type(value).__name__}")


def _yaml_mapping_entry_lines(key_prefix: str, item: Any, nested_indent: int) -> list[str]:
    if _is_yaml_scalar(item):
        return [f"{key_prefix} {_yaml_scalar(item)}"]
    if isinstance(item, Mapping):
        if not item:
            return [f"{key_prefix} {{}}"]
        return [key_prefix, *_yaml_lines(item, nested_indent)]
    if isinstance(item, (list, tuple)):
        if not item:
            return [f"{key_prefix} []"]
        return [key_prefix, *_yaml_lines(list(item), nested_indent)]
    raise TypeError(f"unsupported YAML metadata type {type(item).__name__}")


def _yaml_lines(value: Any, indent: int = 0) -> list[str]:
    prefix = " " * indent
    lines: list[str] = []
    if isinstance(value, Mapping):
        for key, item in value.items():
            key_prefix = f"{prefix}{_yaml_key(key)}:"
            lines.extend(_yaml_mapping_entry_lines(key_prefix, item, indent + 2))
        return lines
    if isinstance(value, (list, tuple)):
        for item in value:
            if _is_yaml_scalar(item):
                lines.append(f"{prefix}- {_yaml_scalar(item)}")
            elif isinstance(item, Mapping):
                if item:
                    entries = list(item.items())
                    first_key, first_value = entries[0]
                    first_prefix = f"{prefix}- {_yaml_key(first_key)}:"
                    lines.extend(_yaml_mapping_entry_lines(first_prefix, first_value, indent + 4))
                    if len(entries) > 1:
                        lines.extend(_yaml_lines(dict(entries[1:]), indent + 2))
                else:
                    lines.append(f"{prefix}- {{}}")
            elif isinstance(item, (list, tuple)):
                if item:
                    lines.append(f"{prefix}-")
                    lines.extend(_yaml_lines(list(item), indent + 2))
                else:
                    lines.append(f"{prefix}- []")
            else:
                raise TypeError(f"unsupported YAML metadata type {type(item).__name__}")
        return lines
    raise TypeError("YAML metadata root must be a mapping")


def _yaml_frontmatter(metadata: Mapping[str, Any]) -> str:
    lines = _yaml_lines(metadata)
    return "---\n" + "\n".join(lines) + "\n---\n\n"


def _inline_code(value: Any) -> str:
    text = str(value).replace("\n", " ")
    if "`" not in text:
        return f"`{text}`"
    return f"<code>{html.escape(text)}</code>"


def _table_text(value: Any) -> str:
    return str(value).replace("\n", " ").replace("|", "\\|")


def _percent(rate: float | None) -> str:
    if rate is None:
        return "n/a"
    return f"{rate * 100.0:.1f}%"


def _count_rate(passed: int | None, total: int | None, rate: float | None) -> str:
    if passed is not None and total is not None:
        if total == 0:
            return "n/a"
        return f"{passed}/{total} ({_percent(rate)})"
    if rate is not None:
        return _percent(rate)
    return "n/a"


def _dataset_fact(dataset_stats: Mapping[str, Any]) -> dict[str, Any]:
    train_task_ids = _first_present(dataset_stats, "train_task_ids")
    train_task_count = _integer_field(dataset_stats, "dataset train_task_count", "train_task_count")
    if train_task_count is None and train_task_ids is not None:
        train_task_count = len(_string_list(train_task_ids, "dataset train_task_ids"))
    return {
        "pretty_name": _optional_nonempty_string(
            _first_present(dataset_stats, "pretty_name", "dataset_name", "name"),
            "dataset pretty_name",
        ),
        "schema_version": _optional_nonempty_string(
            _first_present(dataset_stats, "dataset_schema_version", "schema_version"),
            "dataset schema_version",
        ),
        "example_count": _integer_field(dataset_stats, "dataset example_count", "example_count"),
        "positive_count": _integer_field(dataset_stats, "dataset positive_count", "positive_count"),
        "correction_count": _integer_field(dataset_stats, "dataset correction_count", "correction_count"),
        "train_task_count": train_task_count,
        "dataset_digest": _digest_field(dataset_stats, "dataset digest", "dataset_digest", "dataset_sha256"),
        "payload_digest": _digest_field(dataset_stats, "dataset payload digest", "payload_sha256", "fileset_sha256"),
        "file_count": _integer_field(dataset_stats, "dataset file_count", "file_count", "payload_file_count"),
        "total_bytes": _integer_field(dataset_stats, "dataset total_bytes", "total_bytes", "payload_total_bytes"),
        "source_evidence_digests": _digest_list(
            dataset_stats.get("source_evidence_digests"),
            "dataset source_evidence_digests",
        ),
        "language": _string_list(dataset_stats.get("language"), "dataset language"),
        "pass_k_gate": (
            dict(_require_mapping(dataset_stats["pass_k_gate"], "dataset pass_k_gate"))
            if dataset_stats.get("pass_k_gate") is not None
            else None
        ),
    }


def _normalized_oracle_rows(evidence_summary: Mapping[str, Any]) -> list[dict[str, Any]]:
    raw_rows = evidence_summary.get("oracle_stats", evidence_summary.get("oracles", []))
    rows: list[dict[str, Any]] = []
    if isinstance(raw_rows, Mapping):
        iterable = []
        for oracle, values in raw_rows.items():
            if not isinstance(values, Mapping):
                raise TypeError("oracle statistics entries must be mappings")
            row = dict(values)
            row.setdefault("oracle", oracle)
            iterable.append(row)
    elif isinstance(raw_rows, Sequence) and not isinstance(raw_rows, (str, bytes)):
        iterable = list(raw_rows)
    else:
        raise TypeError("evidence oracle_stats must be a sequence or mapping")

    for index, raw_row in enumerate(iterable):
        row = _require_mapping(raw_row, f"oracle_stats[{index}]")
        oracle = _optional_nonempty_string(row.get("oracle", row.get("verifier")), "oracle name")
        if oracle is None:
            raise ValueError("oracle statistics require a non-empty oracle name")
        normalized = {
            "oracle": oracle,
            "final_verdict_count": _integer_field(row, "oracle final_verdict_count", "final_verdict_count"),
            "final_passed_count": _integer_field(row, "oracle final_passed_count", "final_passed_count"),
            "final_pass_rate": _rate_field(row, "oracle final_pass_rate", "final_pass_rate"),
            "final_incomplete_count": _integer_field(row, "oracle final_incomplete_count", "final_incomplete_count"),
            "iteration_verdict_count": _integer_field(
                row,
                "oracle iteration_verdict_count",
                "iteration_verdict_count",
                "verdict_count",
            ),
            "iteration_passed_count": _integer_field(
                row,
                "oracle iteration_passed_count",
                "iteration_passed_count",
                "passed_count",
            ),
            "iteration_pass_rate": _rate_field(row, "oracle iteration_pass_rate", "iteration_pass_rate", "pass_rate"),
            "iteration_incomplete_count": _integer_field(
                row,
                "oracle iteration_incomplete_count",
                "iteration_incomplete_count",
            ),
            "iteration_required_check_count": _integer_field(
                row,
                "oracle iteration_required_check_count",
                "iteration_required_check_count",
                "required_check_count",
            ),
            "iteration_passed_check_count": _integer_field(
                row,
                "oracle iteration_passed_check_count",
                "iteration_passed_check_count",
                "passed_check_count",
            ),
            "iteration_check_pass_rate": _rate_field(
                row,
                "oracle iteration_check_pass_rate",
                "iteration_check_pass_rate",
                "check_pass_rate",
            ),
        }
        rows.append({key: value for key, value in normalized.items() if value is not None})

    if not rows:
        for oracle in _string_list(evidence_summary.get("oracle_types"), "evidence oracle_types"):
            rows.append({"oracle": oracle})
    return sorted(rows, key=lambda item: item["oracle"])


def _evidence_bundles(evidence_summary: Mapping[str, Any]) -> list[dict[str, Any]]:
    raw_bundles = evidence_summary.get("bundles", [])
    if raw_bundles is None:
        return []
    if not isinstance(raw_bundles, Sequence) or isinstance(raw_bundles, (str, bytes)):
        raise TypeError("evidence bundles must be a sequence")
    bundles: list[dict[str, Any]] = []
    for index, raw_bundle in enumerate(raw_bundles):
        bundle = dict(_require_mapping(raw_bundle, f"evidence bundles[{index}]"))
        digest = _optional_digest(
            bundle.get("evidence_digest", bundle.get("digest")),
            "evidence bundle digest",
        )
        if digest is not None:
            bundle["evidence_digest"] = digest
        file_sha256 = _optional_digest(bundle.get("evidence_file_sha256"), "evidence file SHA-256")
        if file_sha256 is not None:
            bundle["evidence_file_sha256"] = file_sha256
        bundles.append(bundle)
    return bundles


def _evidence_fact(evidence_summary: Mapping[str, Any]) -> dict[str, Any]:
    bundles = _evidence_bundles(evidence_summary)
    digests = _digest_list(
        _first_present(evidence_summary, "source_evidence_digests", "evidence_digests", "evidence_hashes"),
        "evidence source_evidence_digests",
    )
    if not digests:
        digests = sorted(
            {
                bundle["evidence_digest"]
                for bundle in bundles
                if isinstance(bundle.get("evidence_digest"), str)
            }
        )
    bundle_count = _integer_field(evidence_summary, "evidence bundle_count", "bundle_count", "evidence_count")
    if bundle_count is None:
        bundle_count = len(bundles) if bundles else len(digests)

    outcomes_raw = evidence_summary.get("outcome_status_counts", {})
    if not isinstance(outcomes_raw, Mapping):
        raise TypeError("evidence outcome_status_counts must be a mapping")
    outcomes: dict[str, int] = {}
    for status, count in outcomes_raw.items():
        if not isinstance(status, str) or not status.strip():
            raise ValueError("evidence outcome statuses must be non-empty strings")
        outcomes[status] = _optional_nonnegative_int(count, "evidence outcome count") or 0

    oracle_types = _string_list(evidence_summary.get("oracle_types"), "evidence oracle_types")
    rows = _normalized_oracle_rows(evidence_summary)
    if not oracle_types:
        oracle_types = sorted({row["oracle"] for row in rows})

    reproduction = _optional_nonempty_string(
        evidence_summary.get("reproduction_command"),
        "evidence reproduction_command",
    ) or DEFAULT_REPRODUCTION_COMMAND
    evidence_schema = _optional_nonempty_string(
        evidence_summary.get("evidence_schema_version"),
        "evidence schema version",
    ) or DEFAULT_EVIDENCE_SCHEMA_VERSION

    return {
        "schema_version": evidence_schema,
        "bundle_count": bundle_count,
        "oracle_types": sorted(oracle_types),
        "oracle_stats": rows,
        "final_verdict_count": _integer_field(
            evidence_summary,
            "evidence final_verdict_count",
            "final_verdict_count",
        ),
        "final_passed_count": _integer_field(
            evidence_summary,
            "evidence final_passed_count",
            "final_passed_count",
        ),
        "final_pass_rate": _rate_field(evidence_summary, "evidence final_pass_rate", "final_pass_rate", "pass_rate"),
        "iteration_verdict_count": _integer_field(
            evidence_summary,
            "evidence iteration_verdict_count",
            "iteration_verdict_count",
            "verdict_count",
        ),
        "iteration_passed_count": _integer_field(
            evidence_summary,
            "evidence iteration_passed_count",
            "iteration_passed_count",
            "passed_count",
        ),
        "iteration_pass_rate": _rate_field(
            evidence_summary,
            "evidence iteration_pass_rate",
            "iteration_pass_rate",
        ),
        "outcome_status_counts": dict(sorted(outcomes.items())),
        "source_evidence_digests": sorted(digests),
        "bundles": sorted(bundles, key=lambda item: item.get("evidence_digest", "")),
        "reproduction_command": reproduction,
    }


def _size_category(example_count: int | None) -> str | None:
    if example_count is None:
        return None
    bands = (
        (1_000, "n<1K"),
        (10_000, "1K<n<10K"),
        (100_000, "10K<n<100K"),
        (1_000_000, "100K<n<1M"),
        (10_000_000, "1M<n<10M"),
        (100_000_000, "10M<n<100M"),
        (1_000_000_000, "100M<n<1B"),
    )
    for upper, label in bands:
        if example_count < upper:
            return label
    return "n>1B"


def _publication_bundle_metadata(evidence: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for bundle in evidence.get("bundles", []):
        row: dict[str, Any] = {}
        for key in (
            "bundle_id",
            "evidence_digest",
            "evidence_file_sha256",
            "task_id",
            "task_kind",
            "outcome_status",
            "final_verifier",
            "final_passed",
        ):
            if bundle.get(key) is not None:
                row[key] = bundle[key]
        if row:
            rows.append(row)
    return rows


def _verification_metadata(dataset: Mapping[str, Any], evidence: Mapping[str, Any]) -> dict[str, Any]:
    metadata: dict[str, Any] = {
        "schema_version": VERIFICATION_CARD_SCHEMA_VERSION,
        "evidence_schema_version": evidence["schema_version"],
        "bundle_count": evidence["bundle_count"],
        "oracle_types": evidence["oracle_types"],
        "outcome_status_counts": evidence["outcome_status_counts"],
        "source_evidence_digests": evidence["source_evidence_digests"],
        "reproduction_command": evidence["reproduction_command"],
    }
    optional_keys = (
        "final_verdict_count",
        "final_passed_count",
        "final_pass_rate",
        "iteration_verdict_count",
        "iteration_passed_count",
        "iteration_pass_rate",
    )
    for key in optional_keys:
        if evidence.get(key) is not None:
            metadata[key] = evidence[key]
    publication_bundles = _publication_bundle_metadata(evidence)
    if publication_bundles:
        metadata["evidence_bundles"] = publication_bundles
    if evidence["oracle_stats"]:
        metadata["oracle_stats"] = evidence["oracle_stats"]
    if dataset.get("dataset_digest") is not None:
        metadata["dataset_digest"] = dataset["dataset_digest"]
    if dataset.get("payload_digest") is not None:
        metadata["payload_sha256"] = dataset["payload_digest"]
    if dataset.get("pass_k_gate") is not None:
        metadata["pass_k_gate"] = dataset["pass_k_gate"]
    return metadata


def _format_outcomes(outcomes: Mapping[str, int]) -> str:
    if not outcomes:
        return "n/a"
    return ", ".join(f"{_inline_code(status)} ({count})" for status, count in sorted(outcomes.items()))


def _dataset_summary_lines(dataset: Mapping[str, Any]) -> list[str]:
    lines = ["## Dataset summary", ""]
    schema = dataset.get("schema_version")
    if schema is not None:
        lines.append(f"- Artifact schema: {_inline_code(schema)}")
    example_count = dataset.get("example_count")
    if example_count is not None:
        composition: list[str] = []
        if dataset.get("positive_count") is not None:
            composition.append(f"{dataset['positive_count']} positive")
        if dataset.get("correction_count") is not None:
            composition.append(f"{dataset['correction_count']} correction")
        suffix = f" ({', '.join(composition)})" if composition else ""
        lines.append(f"- Examples: **{example_count}**{suffix}")
    if dataset.get("train_task_count") is not None:
        lines.append(f"- Distinct training tasks: **{dataset['train_task_count']}**")
    if dataset.get("dataset_digest") is not None:
        lines.append(f"- Dataset file SHA-256: {_inline_code(dataset['dataset_digest'])}")
    if dataset.get("payload_digest") is not None:
        lines.append(f"- Payload file-set SHA-256: {_inline_code(dataset['payload_digest'])}")
    if dataset.get("file_count") is not None and dataset.get("total_bytes") is not None:
        lines.append(f"- Payload files: **{dataset['file_count']}** ({dataset['total_bytes']} bytes, excluding this card)")
    return lines


def _verification_lines(evidence: Mapping[str, Any]) -> list[str]:
    final_rate = _count_rate(
        evidence.get("final_passed_count"),
        evidence.get("final_verdict_count"),
        evidence.get("final_pass_rate"),
    )
    iteration_rate = _count_rate(
        evidence.get("iteration_passed_count"),
        evidence.get("iteration_verdict_count"),
        evidence.get("iteration_pass_rate"),
    )
    lines = [
        "## Verification provenance",
        "",
        "LISA attaches independent verifier outcomes to the training rows derived from them. Oracle verdicts are the correctness evidence for inclusion. The rates below describe the composition of the source evidence set.",
        "",
        f"- Source evidence bundles: **{evidence['bundle_count']}**",
        f"- Final verifier pass rate: **{final_rate}**",
        f"- Iteration verifier pass rate: **{iteration_rate}**",
        f"- Outcome distribution: {_format_outcomes(evidence['outcome_status_counts'])}",
        "",
        "### Oracle coverage",
        "",
        "| Oracle | Final verdicts passed | Iteration verdicts passed | Iteration required checks passed |",
        "|---|---:|---:|---:|",
    ]
    if evidence["oracle_stats"]:
        for row in evidence["oracle_stats"]:
            final_cell = _count_rate(
                row.get("final_passed_count"),
                row.get("final_verdict_count"),
                row.get("final_pass_rate"),
            )
            iteration_cell = _count_rate(
                row.get("iteration_passed_count"),
                row.get("iteration_verdict_count"),
                row.get("iteration_pass_rate"),
            )
            check_cell = _count_rate(
                row.get("iteration_passed_check_count"),
                row.get("iteration_required_check_count"),
                row.get("iteration_check_pass_rate"),
            )
            lines.append(f"| {_table_text(row['oracle'])} | {final_cell} | {iteration_cell} | {check_cell} |")
    else:
        lines.append("| n/a | n/a | n/a | n/a |")

    lines.extend(
        [
            "",
            "### Evidence hashes",
            "",
            "Each digest below is the SHA-256 of the canonical JSON representation of one LISA evidence bundle. Canonical digests are stable across insignificant JSON whitespace and key ordering differences.",
            "",
        ]
    )
    bundles = evidence["bundles"]
    if bundles:
        for bundle in bundles:
            digest = bundle.get("evidence_digest")
            if digest is None:
                continue
            details: list[str] = []
            if bundle.get("bundle_id"):
                details.append(f"bundle {_inline_code(bundle['bundle_id'])}")
            if bundle.get("task_id"):
                details.append(f"task {_inline_code(bundle['task_id'])}")
            if bundle.get("outcome_status"):
                details.append(f"outcome {_inline_code(bundle['outcome_status'])}")
            final_passed = bundle.get("final_passed")
            if final_passed is True:
                details.append("final verdict passed")
            elif final_passed is False:
                details.append("final verdict failed")
            detail_text = " — " + "; ".join(details) if details else ""
            lines.append(f"- {_inline_code(digest)}{detail_text}")
    else:
        for digest in evidence["source_evidence_digests"]:
            lines.append(f"- {_inline_code(digest)}")
    if not evidence["source_evidence_digests"]:
        lines.append("- No evidence digests were supplied.")

    lines.extend(
        [
            "",
            "### Reproduction",
            "",
            "For any referenced source bundle available locally, replay the independent verification without a provider or network:",
            "",
            "```bash",
            evidence["reproduction_command"],
            "```",
            "",
            "Match the bundle's canonical evidence digest to the list above before comparing verifier verdicts. Replay requires access to the referenced bundle directory and its hash-pinned artifacts.",
        ]
    )
    return lines


def _pass_k_gate_lines(dataset: Mapping[str, Any]) -> list[str]:
    gate = dataset.get("pass_k_gate")
    if gate is None:
        return []
    decision = gate.get("decision") or "not recorded"
    k_value = gate.get("k") if gate.get("k") is not None else "not recorded"
    result = "passed" if gate.get("passed") is True else "did not pass"
    lines = [
        "### Pass^k promotion gate",
        "",
        "The training-loop evidence colocated with this dataset records the promotion gate applied after training. This gate evaluates a candidate checkpoint; it is distinct from the row-level verifier filtering described above.",
        "",
        f"- Metric: {_inline_code(gate.get('metric', 'pass_at_k'))} with k = **{k_value}**",
        f"- Baseline: **{gate.get('baseline')}**; candidate: **{gate.get('candidate')}**; delta: **{gate.get('delta')}**",
        f"- Minimum required improvement: **{gate.get('min_improvement')}**; strict improvement required: `{str(gate.get('strict_improvement_required')).lower()}`",
        f"- Gate result: **{result}**; training-loop decision: {_inline_code(decision)}",
    ]
    if gate.get("loop_evidence_digest") is not None:
        lines.append(f"- Loop evidence digest: {_inline_code(gate['loop_evidence_digest'])}")
    if gate.get("eval_report_digest") is not None:
        lines.append(f"- Evaluation report digest: {_inline_code(gate['eval_report_digest'])}")
    if gate.get("eval_suite_digest") is not None:
        lines.append(f"- Evaluation suite digest: {_inline_code(gate['eval_suite_digest'])}")
    return lines


def _format_lines(dataset: Mapping[str, Any]) -> list[str]:
    schema = dataset.get("schema_version")
    lines = ["## Dataset format", ""]
    if schema == "lisa.loop-dataset/v1alpha1":
        lines.extend(
            [
                "The primary artifact is `dataset.json` in LISA's post-training dataset schema. Rows with `kind` equal to `positive` are verifier-passed SFT examples. Rows with `kind` equal to `correction` are preference examples whose `chosen` completion passed independent verification and whose `rejected` completion came from an earlier failed attempt on the same task.",
                "",
                "Each row carries source trace digests, and the dataset provenance carries the source evidence digests used for train/eval separation and lineage checks.",
            ]
        )
    elif schema is not None:
        lines.append(f"The primary dataset artifact declares schema {_inline_code(schema)}. Inspect the files in this repository for the exact row layout.")
    else:
        lines.append("Inspect the files in this repository for the exact row layout. The verification metadata above identifies the evidence lineage independently of any particular storage format.")
    return lines


def _limitations_lines() -> list[str]:
    return [
        "## Scope and limitations",
        "",
        "- Verification covers the properties represented by the referenced oracle checks for the captured workspaces.",
        "- Source pass rates describe the evidence mixture used for filtering and preference construction; they do not measure a trained model.",
        "- Canonical digests identify evidence content. Replaying a verdict requires access to the corresponding evidence bundle directory.",
    ]


def build_card(dataset_stats: Mapping[str, Any], evidence_summary: Mapping[str, Any], license: str) -> str:
    """Build a Hugging Face dataset card with verification provenance.

    ``dataset_stats`` is a plain mapping of payload statistics.  The preferred
    keys are ``schema_version``, ``example_count``, ``positive_count``,
    ``correction_count``, ``train_task_count``, ``dataset_digest``,
    ``payload_sha256``, ``file_count``, and ``total_bytes``.

    ``evidence_summary`` is preferably the mapping returned by
    ``lisa.hub.datasets.summarize_evidence_bundles``.  Its verification counts,
    oracle rows, outcome counts, and canonical evidence digests are copied into
    both the YAML frontmatter and the human-readable provenance section.
    """

    dataset_input = _require_mapping(dataset_stats, "dataset_stats")
    evidence_input = _require_mapping(evidence_summary, "evidence_summary")
    license_text = _optional_nonempty_string(license, "license")
    if license_text is None:
        raise ValueError("license must be a non-empty string")

    dataset = _dataset_fact(dataset_input)
    evidence = _evidence_fact(evidence_input)

    pretty_name = dataset.get("pretty_name") or "LISA verifier-filtered agent trajectories"
    metadata: dict[str, Any] = {
        "license": license_text,
        "pretty_name": pretty_name,
        "language": dataset.get("language") or ["code"],
        "tags": [
            "lisa",
            "agent-post-training",
            "oracle-verification",
            "verifier-filtered",
        ],
        "task_categories": ["text-generation"],
        "verification": _verification_metadata(dataset, evidence),
    }
    size_category = _size_category(dataset.get("example_count"))
    if size_category is not None:
        metadata["size_categories"] = [size_category]

    lines: list[str] = [f"# {pretty_name}", ""]
    lines.extend(_dataset_summary_lines(dataset))
    lines.append("")
    lines.extend(_verification_lines(evidence))
    gate_lines = _pass_k_gate_lines(dataset)
    if gate_lines:
        lines.append("")
        lines.extend(gate_lines)
    lines.append("")
    lines.extend(_format_lines(dataset))
    lines.append("")
    lines.extend(_limitations_lines())
    return _yaml_frontmatter(metadata) + "\n".join(lines).rstrip() + "\n"
