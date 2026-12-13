# LISA control plane — offline-first, near-stdlib core.
# Build:  docker build -t lisa .
# Run:    docker run --rm lisa demo
# Verify: docker run --rm lisa run --suite fixtures/infra-config --out /tmp/check
FROM python:3.12-slim AS build
WORKDIR /opt/lisa
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN python -m pip install --no-cache-dir --prefix=/install .

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY --from=build /install /usr/local
WORKDIR /workspace
COPY fixtures ./fixtures
RUN useradd --create-home --uid 10001 lisa && chown -R lisa:lisa /workspace
USER lisa
# Build-time smoke gate: the image is broken if the control plane cannot run offline.
RUN python -m lisa --help >/dev/null && lisa validate --task fixtures/infra-config/dockerfile-latest-no-user --format json >/dev/null
ENTRYPOINT ["lisa"]
CMD ["--help"]
