# Contributing

Thank you for helping build this project. It is an alpha-quality verification control plane, so correctness of contracts matters more than feature count.

This document follows the Kubernetes community model at project scale: significant changes land through a documented proposal process, every merge carries verification evidence, and no capability — however important — bypasses the process. The eBPF merge history is the reference example: a technology that redefined the kernel still went through years of staged review, subsystem by subsystem. We want the same property here: anything merged can be trusted because the process that admitted it is visible.

## Development setup

```bash
python -m venv .venv
# PowerShell: .venv\Scripts\Activate.ps1
# Git Bash:   source .venv/Scripts/activate
# Unix:       source .venv/bin/activate
python -m pip install -e .[dev]
python -m pytest
ruff check --no-cache src tests
python -m compileall -q src/practicum
practicum demo --out .practicum/check-demo
```

The mock provider, fixture suite, tests, and replay paths must work offline without API keys.

## Workflow: issues and pull requests

Work is tracked in GitHub issues and lands through pull requests, including work by maintainers.

1. **Open or pick an issue.** Non-trivial work starts as an issue describing the problem and acceptance criteria, not the solution. Trivial fixes (typos, comment corrections) may go directly to a PR.
2. **Propose before implementing when contracts change.** See the proposal process below.
3. **Branch and implement.** Branch names: `<area>/<short-description>` (e.g. `storage/s3-backend`, `oracle/shacl-first-slice`).
4. **Open a PR.** The PR description states what user-visible path was verified and how. Reference the issue (`Closes #NN`).
5. **Review and merge.** Maintainers review for contract correctness first, implementation quality second. Green CI is necessary but not sufficient — the evidence requirement below must be met.

## Verification evidence requirement

Tests passing is not the bar. A change is complete when:

1. tests pass locally and in CI;
2. the user-visible path affected by the change is verified — for verifier or runner changes this means a real `practicum run`/`replay` cycle whose evidence bundle demonstrates the new behavior;
3. documentation is updated for contract, CLI, schema, or behavior changes;
4. generated `.practicum/` output is not included in the patch.

For changes to verification logic itself, say explicitly which fixture or scenario exercises the new verdict path. A verifier change without demonstrated verdicts is unfinished work.

## Proposal process (KEP-lite)

Contract-sensitive changes require a short design proposal **before** implementation. The bar scales with blast radius:

| Change class | Requirement |
|---|---|
| Bug fix, test addition, docs, internal refactor with no contract change | PR directly |
| New fixture, new CLI flag, additive optional behavior | Issue with acceptance criteria |
| Schema change, verifier semantics, evidence format, replay behavior, architecture-layer changes | Proposal document in `docs/proposals/NNNN-title.md` reviewed before implementation |

A proposal is one to two pages: problem, evidence the problem is real, design, what becomes incompatible, verification plan. Number sequentially. Proposals are reviewed in PR like code; the implementation PR references the accepted proposal.

### Contract-sensitive areas

Treat these files as compatibility surfaces:

- `src/practicum/task.py` — task schema;
- `src/practicum/models.py` — statuses and result shapes;
- `src/practicum/verifiers/` — independent oracle behavior;
- `src/practicum/evidence.py` and runner evidence construction — replay compatibility;
- `src/practicum/patch.py` — workspace safety.

Schema IDs such as `practicum.cli-result/v1alpha1` are versioned contracts: they never change in place, only by versioned successor.

## Required change discipline

- Keep runtime dependencies minimal and justified; the near-stdlib core is a deliberate supply-chain posture. New runtime dependencies need justification in the PR and are themselves a review item.
- Do not weaken tests, verifier checks, path safety, or schema validation to make a change pass.
- Do not add secrets, customer data, proprietary code, benchmark hype, or unsupported performance claims.
- Do not introduce autonomous production mutation. The product boundary is patch generation plus offline validation.
- Use Conventional Commits.
- Claims about external integrations require exercised evidence: an integration is claimed only after it has been run end to end with recorded output. Model and library compatibility claims must be verified live, never recalled from memory.

## Fixture contributions

New infrastructure repair fixtures must be small, realistic, non-customer-derived, and offline-validatable. Every fixture needs:

- broken input below `input/`;
- `task.yaml` with a provider-visible goal and independent verifier expectations;
- `explanation.md` describing the misconfiguration and repair intent;
- no secrets, real customer identifiers, or offensive security content.

A deterministic mock repair is welcome for regression coverage, but fixtures should not exist merely to make the mock look capable. Interesting fixtures expose relational constraints, verifier failure modes, repair iteration, or evidence quality.

## Reporting security issues

Do not open public issues for vulnerabilities. Follow `SECURITY.md`.
