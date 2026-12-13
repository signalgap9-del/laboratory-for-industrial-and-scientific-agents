# Examples

These examples are local/offline unless explicitly noted. They are not benchmark scripts.

## Run one fixture through the Python API

```bash
PYTHONPATH=src python examples/run_one_fixture.py
```

The script writes output below `.lisa/example-api` and prints the evidence/report paths.

## CLI examples

```bash
lisa demo
lisa inspect --task fixtures/infra-config/k8s-service-selector-mismatch --role solver --format json
lisa run --task fixtures/infra-config/k8s-service-selector-mismatch
lisa run --suite fixtures/infra-config --out .lisa/example-suite
lisa replay .lisa/example-suite/bundles/<bundle-name>
```

## External solver loop

This is the vendor-neutral path for Claude Code, Codex-style tools, OpenHands, CI, and custom agents:

```bash
lisa inspect --task fixtures/infra-config/dockerfile-latest-no-user --role solver --format json
# Copy the declared input files into your own workspace, then edit the copy.
lisa verify --task fixtures/infra-config/dockerfile-latest-no-user --workspace /path/to/copied-workspace --format json
```

The verifier judges the copied workspace; it does not know or care which agent produced it.

## Managed external-agent provider examples

Offline contract demonstration — deterministic and not model intelligence:

```bash
lisa run --task fixtures/infra-config/dockerfile-latest-no-user \
  --provider external \
  --external-command "python "{invocation_cwd}/examples/fake_external_agent.py" --workspace "{workspace}""
```

Real installed coding-agent CLIs:

```bash
lisa run --task fixtures/infra-config/dockerfile-latest-no-user \
  --provider claude-code --external-max-budget-usd 0.50

lisa run --task fixtures/infra-config/dockerfile-latest-no-user \
  --provider codex
```

The provider runs the agent inside a disposable copy, converts declared file edits into a unified diff, and leaves patch application and verification to the runner. Live behavior depends on the installed agent version, authentication, model access, and budget.

## Optional OpenAI-compatible local endpoint

See `openai-compatible.md`. No endpoint, key, or model is configured by default.
