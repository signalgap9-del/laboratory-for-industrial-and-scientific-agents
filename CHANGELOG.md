# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project intends to follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html) with limited pre-1.0 compatibility guarantees.

## [Unreleased]

### Added

- Numeric tolerance contracts for `yaml_value`, `k8s_value`, and `tofu_value` verifier expectations, with explicit reference value, absolute tolerance, and per-tolerance reason.
- Machine-readable `numeric_comparison` check evidence and matching `verification-result` JSON Schema definition.
- Frozen numeric regression fixtures in evidence replay, using narrow FieldCraft-style bands to detect verifier drift independently of task-level tolerance pass/fail.
- `practicum oracle` generation of `docs/oracle.md` from deterministic fixture runs and replay checks, including numeric reference/tolerance/reason/error/band rows.
- Literature anchors for QIF/NIST measurement-conformance evidence requirements and the frozen-oracle regression pattern in the math-and-literature map.

## [0.1.0] - 2026-12-05

Initial local maintainer-grade scaffold. This is an alpha-quality working slice, not a public production release.

### Added

- Python package and `practicum` CLI with `demo`, `run --task`, `run --suite`, and `replay` commands.
- Offline solver loop: fixture loading, isolated input copy, unified-diff proposal, transactional patch application, independent verification, bounded repair, terminal status assignment, and evidence emission.
- Deterministic rule-based mock provider requiring no API key or network.
- Experimental explicitly configured OpenAI-compatible chat-completions adapter with no default endpoint or credential.
- Independent infrastructure verifier for GitHub Actions YAML, Dockerfile, Kubernetes YAML, and a small OpenTofu/Terraform HCL subset.
- Eight infrastructure configuration repair fixtures across those four families.
- JSON evidence bundles, Markdown reports, artifact hashing, source-input immutability checks, timing/cost placeholder model, and provider-free replay.
- Apache-2.0 license, contribution, security, conduct, governance, maintainer, citation, roadmap, architecture, solver-pack, verifier, evidence, provider, and maintainer-workflow documentation.
- Unit, CLI, offline, replay, and workspace-isolation tests.
