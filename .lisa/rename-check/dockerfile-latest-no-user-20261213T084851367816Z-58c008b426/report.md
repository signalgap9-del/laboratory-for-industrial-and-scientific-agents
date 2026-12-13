# LISA report: dockerfile-latest-no-user

- **Status:** `solved`
- **Outcome reason:** all applicable verifier checks passed
- **Task kind:** `dockerfile`
- **Iterations used:** 1
- **Input SHA-256:** `58c008b42656fe5c7a145d60434921e3e596275fee1cf2aac405c6ce4b213f94`
- **Cost accounting:** v0.1 records provider-reported cost when available and otherwise leaves cost null; no vendor pricing is estimated

Every applicable independent verifier check passed.

## Task

Pin the Python base image and run as a non-root user

Repair a small application Dockerfile that uses python:latest, exposes no application port, and never drops privileges.

## Verification summary

- Verifier: `infra-config-verifier/v0.1`
- Completed: `True`
- Required checks passed: `12/12`
- Score: `1.0`

| Check | Result | Message |
|---|---:|---|
| `input.file_exists.Dockerfile` | PASS | declared input file Dockerfile is present |
| `input.utf8.Dockerfile` | PASS | Dockerfile is valid UTF-8 |
| `structure.dockerfile.parse` | PASS | Dockerfile instructions parsed |
| `structure.dockerfile.first_instruction_from` | PASS | first instruction is FROM |
| `structure.dockerfile.execution_instruction` | PASS | CMD or ENTRYPOINT is present |
| `lint.dockerfile.no_latest_base_image` | PASS | no base image uses implicit or explicit latest |
| `lint.dockerfile.no_add_instruction` | PASS | ADD is not used |
| `lint.dockerfile.nonroot_user` | PASS | final USER is a named non-root user |
| `docker.base-image-pinned` | PASS | FROM instruction requirement satisfied |
| `docker.port-exposed` | PASS | EXPOSE instruction requirement satisfied |
| `docker.user-is-app` | PASS | USER instruction requirement satisfied |
| `docker.cmd-present` | PASS | CMD instruction requirement satisfied |

## Iterations

### Iteration 1

- Apply status: `applied`
- Patch SHA-256: `22ec805940b0f1717b6bb0f3388100861ec58c3f176bbbe4038237a958160a77`
- Duration: `10.721 ms`
- Provider rationale: deterministic offline repair rules: pin base image, add EXPOSE port, add non-root USER
- Verification after iteration: `12/12` checks passed

```diff
--- a/Dockerfile
+++ b/Dockerfile
@@ -1,7 +1,9 @@
-FROM python:latest
-WORKDIR /app
-RUN useradd --system --create-home app
-COPY requirements.txt .
-RUN pip install --no-cache-dir -r requirements.txt
-COPY app.py .
-CMD ["python","app.py"]
+FROM python:3.12-slim
+WORKDIR /app
+RUN useradd --system --create-home app
+COPY requirements.txt .
+RUN pip install --no-cache-dir -r requirements.txt
+COPY app.py .
+EXPOSE 8080
+USER app
+CMD ["python","app.py"]
```

## Artifacts

| Path | SHA-256 | Bytes |
|---|---|---:|
| `artifacts/final/Dockerfile` | `dce0c41910e046fbbd10a7debde0ecf018eec43f537e5d64935f161b0744994f` | 208 |
| `artifacts/input/Dockerfile` | `97c71c6a1c551c1791f3e3230d646f4ce03915ffc92edb322debb002646a6dc7` | 184 |
| `artifacts/iterations/001.patch` | `22ec805940b0f1717b6bb0f3388100861ec58c3f176bbbe4038237a958160a77` | 458 |

## Replay

```bash
lisa replay /path/to/this/evidence-bundle
```

Replay reconstructs the embedded task specification and final artifact files; it does not invoke the original solver or provider.
