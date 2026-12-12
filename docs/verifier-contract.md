# Verifier contract

A verifier is the correctness oracle. It is not a solver tool, a reward function controlled by the solver, or a decorative post-processor.

## Interface

```python
class Verifier(Protocol):
    name: str

    def verify(self, task: TaskSpec, workspace: Path) -> VerificationResult:
        ...
```

Required behavior:

- inspect the workspace read-only;
- use the complete `TaskSpec`, including verifier expectations;
- return typed `CheckResult` evidence;
- never invoke or consult the solver;
- never mutate the workspace;
- treat parseable-but-noncompliant files as failed checks, not verifier crashes;
- reserve incomplete verification for actual verifier/configuration/internal errors.

## Result semantics

`VerificationResult.completed=True` means the verifier produced a complete judgement. Every check has severity `error` in the current infrastructure verifier.

- `passed=True`: every required check passed.
- `passed=False` with `passed_count > 0`: partial constraint satisfaction.
- `passed=False` with `passed_count == 0`: no correctness credit.
- `completed=False`: the verifier itself could not produce a trustworthy judgement.

The runner maps these to terminal statuses as documented in `architecture.md`. A verifier must not return self-congratulatory solver metadata as check evidence.

## CheckResult requirements

Each check has:

- stable `check_id`;
- boolean `passed`;
- human-readable `message`;
- severity (`error` or `warning`);
- structured `evidence` mapping.

Check IDs should remain stable across patch iterations so repair feedback can be compared. Evidence should include relevant paths and observed values while avoiding secrets.

## Built-in structural validation

### GitHub Actions

Structural checks cover:

- safe YAML parsing using YAML 1.2-style booleans, so the literal key `on` remains `on`;
- mapping root;
- required top-level `name`, `on`, and `jobs`;
- non-empty jobs mapping;
- job `runs-on` and non-empty mapping-valued `steps`.

This is shape validation, not execution of a workflow and not full GitHub schema validation.

### Dockerfile

Structural and lint checks cover:

- instruction parsing with simple line continuations;
- first instruction is `FROM`;
- `CMD` or `ENTRYPOINT` exists;
- no implicit or explicit `latest` base image;
- no `ADD` instruction;
- final `USER` is present and not root/UID 0.

These are intentionally opinionated basic repair-pack constraints. They are not a complete replacement for Docker BuildKit or policy-as-code tooling.

### Kubernetes

Structural checks cover:

- multi-document safe YAML parsing;
- at least one document;
- `apiVersion`, `kind`, and `metadata.name` on every object;
- workload containers/initContainers have `name` and `image`.

No cluster is contacted. No CRD or Kubernetes schema validation is performed in v0.1.

### OpenTofu/Terraform

Structural validation uses a deliberately small offline HCL subset parser supporting:

- nested blocks and labels;
- attributes with strings, numbers, booleans, null, lists, objects;
- comments and simple references such as `var.name`.

Unsupported features include function calls, conditionals, heredocs, dynamic blocks, and the full HCL expression language. The verifier rejects unsupported syntax loudly as a parse failure rather than guessing.

## Machine-readable expectation types

### Generic text checks

| Type | Required fields | Meaning |
|---|---|---|
| `text_contains` | `file`, `value` | file text contains exact substring |
| `text_not_contains` | `file`, `value` | file text does not contain exact substring |
| `regex` | `file`, `pattern` | multiline regex search matches |
| `regex_absent` | `file`, `pattern` | multiline regex search does not match |

### Generic single-document YAML checks

| Type | Required fields | Meaning |
|---|---|---|
| `yaml_value` | `file`, `path` plus `equals`/`pattern`/numeric contract or neither | path exists, equals a strict value, string fully matches pattern, or numeric value is within tolerance |
| `yaml_mapping_includes` | `file`, `path`, `entries` | mapping at path includes each key/value exactly |

Strict equality is type-sensitive: boolean `true` is not integer `1`, and lists/mappings compare recursively.

### Numeric value comparisons

`yaml_value`, `k8s_value`, and `tofu_value` accept a numeric comparison contract as an alternative to `equals` or `pattern`:

| Field | Contract |
|---|---|
| `reference` | finite numeric reference value |
| `tolerance` | non-negative finite number, interpreted as a symmetric absolute tolerance |
| `tolerance_reason` | non-empty explanation of why that tolerance is appropriate |

The three fields must appear together and cannot be combined with `equals` or `pattern`. A candidate passes when `abs(observed - reference) <= tolerance`; zero tolerance is exact numeric equality. When multiple candidate objects match a Kubernetes or OpenTofu selector, the existing disjunctive semantics apply: one in-tolerance candidate is sufficient.

Numeric checks emit `evidence.numeric_comparison` containing the reference, tolerance, reason, comparison formula, per-candidate observed/error/within-tolerance entries, and best absolute error. `reference` here means the numeric reference value, not a literature citation. The reason is mandatory even for zero tolerance so exactness is an explicit engineering decision rather than an unstated default. For physical measurement packs, measurement uncertainty accompanies conformance decisions as required by the QIF/GUM evidence model; `tolerance_reason` is the minimum provenance contract for exact machine-readable configuration values.

The best-absolute-error numeric candidate is also frozen as `regression_fixture` whenever one exists. Its band follows the FieldCraft oracle pattern: `1e-9 * max(abs(value), abs(reference)) + 1e-3 * tolerance`; when the reference is zero, the comparison tolerance itself is the band because relative scaling collapses. Evidence replay compares the re-verified best candidate against that frozen value and fails the numeric regression check when drift exceeds the band, even if the task-level reference tolerance still passes. The band exists to absorb last-digit numeric/platform drift, not to widen the engineering tolerance.

### Dockerfile checks

| Type | Required fields | Meaning |
|---|---|---|
| `docker_instruction_present` | `instruction`; optional `argument_pattern`, `min_count` | instruction appears with arguments fully matching regex |
| `docker_instruction_absent` | `instruction` | instruction does not appear |

### Kubernetes checks

| Type | Required fields | Meaning |
|---|---|---|
| `k8s_value` | `path`; optional `kind`, `equals`/`pattern`/numeric contract | path exists/matches in first applicable object set or numeric value is within tolerance |
| `k8s_no_latest_tag` | none | no workload image uses implicit/explicit latest |
| `k8s_resources` | none | every container/initContainer has cpu and memory requests and limits |
| `k8s_container_security` | none | containers enforce runAsNonRoot, no privilege escalation, and drop ALL capabilities |
| `k8s_service_selector_matches` | none | every Service selector matches at least one workload pod template label set |

`k8s_service_selector_matches` is relational evidence: it validates across objects rather than checking one YAML document in isolation.

### OpenTofu/Terraform checks

| Type | Required fields | Meaning |
|---|---|---|
| `tofu_block_present` | `block_type`; optional `labels`, `min_count` | matching top-level block exists |
| `tofu_value` | `block_type`; optional `labels`, `path`, `equals`/`pattern`/numeric contract | value exists/matches below the selected block or numeric value is within tolerance |

Nested block lookup is intentionally first-match in v0.1. Use fixture IDs and small fixtures that make the intended object unambiguous.

## Verifier failure versus task failure

Invalid task schemas should ideally fail at load time. Unknown expectation types and expected operational verifier exceptions (`OSError`, `TypeError`, or `ValueError`, including normalized YAML/HCL parse errors) produce incomplete verification and terminal `verifier_failed` with `verifier_error` in the outcome reason. Other exceptions are verifier implementation defects and propagate loudly rather than being converted into a task outcome. By contrast, a syntactically invalid candidate configuration is a normal failed structural check because the verifier can still judge it.

## Authoring guidance

- Prefer a small number of meaningful, stable checks over dozens of brittle textual checks.
- Use structural format checks for validity and expectation checks for task intent.
- Avoid over-constraining incidental formatting unless formatting is the repair objective.
- Do not encode secrets or real customer infrastructure values.
- Relational checks are appropriate when the fault is relational (for example Service selectors and pod labels).
- If a solver can satisfy a check by making the configuration less meaningful, revise the check or add complementary constraints.
