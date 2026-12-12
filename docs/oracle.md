# Practicum oracle evidence

This is generated verification evidence from deterministic fixture runs. Regenerate it with `practicum oracle` after verifier or fixture changes.

This page is fixture regression evidence from the deterministic mock provider. It records independent verifier decisions and replay integrity for the fixture suite.

## Summary

| Metric | Value |
|---|---:|
| Suite | `fixtures/infra-config` |
| Tasks | 8 |
| Solved | 8 |
| Replay failures | 0 |
| Numeric oracle checks | 2 |

## Fixture outcomes

| Task | Kind | Status | Iterations | Required checks | Replay |
|---|---|---:|---:|---:|---:|
| `dockerfile-add-cmd-missing` | `dockerfile` | `solved` | 1 | 12/12 | PASS |
| `dockerfile-latest-no-user` | `dockerfile` | `solved` | 1 | 12/12 | PASS |
| `gha-deploy-key-and-environment` | `github-actions` | `solved` | 1 | 11/11 | PASS |
| `gha-missing-timeout-permissions` | `github-actions` | `solved` | 1 | 9/9 | PASS |
| `k8s-deployment-security-resources` | `kubernetes` | `solved` | 1 | 10/10 | PASS |
| `k8s-service-selector-mismatch` | `kubernetes` | `solved` | 1 | 9/9 | PASS |
| `tofu-missing-version-constraints` | `opentofu` | `solved` | 1 | 8/8 | PASS |
| `tofu-open-admin-security-group` | `opentofu` | `solved` | 1 | 8/8 | PASS |

## Numeric oracle evidence

| Task | Check | Reference | Tolerance | Tolerance reason | Observed | Abs error | Regression band | Band reason | Result |
|---|---|---:|---:|---|---:|---:|---:|---|---:|
| `gha-deploy-key-and-environment` | `gha.deploy-timeout` | 15 | 0 | deployment timeout-minutes is an exact deterministic policy setting in this repair task | 15 | 0 | 1.5e-08 | deterministic artifact extraction; band is 1e-9 of the larger reference/observed magnitude plus 0.1% of the comparison tolerance, absorbing only last-digit numeric drift | PASS |
| `gha-missing-timeout-permissions` | `gha.test-timeout` | 10 | 0 | CI timeout-minutes is an exact deterministic policy setting in this repair task | 10 | 0 | 1e-08 | deterministic artifact extraction; band is 1e-9 of the larger reference/observed magnitude plus 0.1% of the comparison tolerance, absorbing only last-digit numeric drift | PASS |

Numeric rows carry the reference value, absolute tolerance, tolerance reason, best observed value, best absolute error, frozen regression band, and band reason. A regression band is a deterministic re-verification drift detector; engineering tolerance remains the task-level conformance boundary.
