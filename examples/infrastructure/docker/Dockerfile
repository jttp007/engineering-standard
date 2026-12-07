# syntax=docker/dockerfile:1
# check=error=true

# Base image pinned by digest; the tag is for people, the digest is what gets built.
# Update both together (for example with Dependabot or Renovate) and rebuild to pick up patches.
FROM python:3.14-slim-trixie@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604 AS base

# Build stage: anything that needs tools or network belongs here, not in the runtime image.
FROM base AS build
WORKDIR /src
COPY app/ ./app/
# Fails the build on a syntax error before anything reaches the runtime image.
RUN python -m compileall -q app

FROM base AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
# A fixed, non-zero UID and GID so file ownership and Kubernetes runAsUser checks are predictable.
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin app
WORKDIR /app
# Code is owned by root and read-only to the app user, so a compromised process cannot rewrite it.
COPY --from=build --chown=root:root --chmod=0444 /src/app/server.py /app/server.py
USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=2s --timeout=2s --start-period=5s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2)"]
# Exec form: Python is PID 1 and receives SIGTERM directly. The shell form would wrap it in /bin/sh -c.
ENTRYPOINT ["python", "/app/server.py"]
