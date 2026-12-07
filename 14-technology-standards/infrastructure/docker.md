---
id: technology.infrastructure.docker
status: draft
owner: Infrastructure Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Docker

## Version context

- Status on 2026-12-07: **Docker Engine 29** is the supported line (29.10.1, released 2026-11-24). Engine 28 stopped receiving security fixes on 2026-05-13. Engine 29 uses the containerd image store by default for new installations. The current Dockerfile frontend is 1.29.0, and Docker Compose is at 5.8.1.
- What reaches production is the **image**, not the Engine: pin base images by digest, rebuild on a schedule to pick up base-image patches, and record the digest you deploy. The orchestrator's runtime (containerd, CRI-O) runs the image in production; Docker Engine is typically the build and development tool.
- Start Dockerfiles with `# syntax=docker/dockerfile:1` to get the current stable frontend on every build, and add `# check=error=true` so build-check warnings fail the build.
- Tested versions: Docker Engine 29.9.3 with BuildKit and Compose 5.7.1; base image `python:3.14-slim-trixie` pinned by digest (see [infrastructure examples](../../examples/infrastructure/README.md)).

## Recommended architecture and structure

- One service process per container. Configuration comes from the environment and mounted files; state lives in volumes or external services, never in the container's writable layer.
- Use multi-stage builds: compilers, package managers, and test tools stay in build stages, and the runtime stage copies only the artifact. Prefer minimal runtime bases (slim, distroless, or Alpine where musl is acceptable), and use the same base for every service where you can, so patching is one change.
- Keep the build context small with a deny-by-default `.dockerignore` (`**` then `!app/`); this also keeps `.env` files, `.git`, and local credentials out of `COPY . .` by accident.
- Build images once in CI and promote the same digest through environments; do not rebuild per environment.

## Conventions

- Use exec form for `ENTRYPOINT` and `CMD` (`["python", "/app/server.py"]`). With shell form, `/bin/sh -c` is PID 1 and does not pass `SIGTERM` on: in the example, the shell-form image ignored `docker stop` until it was killed after the grace period (exit 137), while the exec-form image exited cleanly in under a second. Build checks report this as `JSONArgsRecommended`.
- The process must handle `SIGTERM`: stop accepting work, finish in-flight requests within the grace period, and exit 0. If it cannot be PID 1 safely (child processes), use `docker run --init` or a small init such as tini.
- Set `USER` to a fixed numeric non-root UID and GID (the example uses 10001). Copy code as root-owned and read-only (`COPY --chown=root:root --chmod=0444`) so a compromised process cannot rewrite it. Listen on ports above 1024.
- Add a `HEALTHCHECK` (or the orchestrator's probe) that tests the service, not just the process. Log to stdout and stderr, one structured event per line.
- Order instructions for caching (dependency manifests before source), and combine `apt-get update` with `install` in one `RUN`, with `--no-install-recommends` and cleanup.

## Dependencies and security

- **Secrets never go in `ARG`, `ENV`, or files copied into the image.** The example passed a token as a build argument and found it in `docker history` and in the saved image; the same token passed with `RUN --mount=type=secret` appeared in neither. Build checks flag secret-like `ARG` and `ENV` names (`SecretsUsedInArgOrEnv`).
- Pin base images by digest and update them with a bot (Dependabot or Renovate) so the change is reviewed. Pin package versions or use lock files inside the build; do not `curl | sh` unpinned installers.
- Scan images for vulnerabilities in CI and in the registry (Docker Scout, Trivy, Grype, or your registry's scanner), with a defined response time per severity ([vulnerability management](../../06-security/vulnerability-management.md)). Generate an SBOM and provenance attestation (`docker buildx build --sbom=true --provenance=mode=max`), and sign images (Sigstore cosign or Notation) if the deployment platform verifies signatures.
- Run containers with the least privilege the platform allows: `--read-only`, `--cap-drop=ALL` (add back only what is needed), `--security-opt=no-new-privileges:true`, memory and PID limits, and the default seccomp and AppArmor or SELinux profiles. Never use `--privileged`, never mount `/var/run/docker.sock` into an application container (it is root on the host), and avoid host networking and host PID namespaces.
- Rootless Docker or user-namespace remapping reduces the impact of a container escape on build and development hosts.

## Testing and performance

- Test the image, not only the code: the example builds the image with checks enabled, runs it with production restrictions, and asserts the UID, a read-only filesystem, zero effective capabilities, a healthy health check, and a clean `SIGTERM` shutdown. Lint Dockerfiles with `docker build --check` (and Hadolint if you want extra rules).
- Keep images small for pull time and attack surface, but measure: a smaller image that rebuilds every dependency on each change can be slower overall. Use BuildKit cache mounts (`RUN --mount=type=cache`) for package caches and a registry cache in CI.
- Set memory and CPU limits in the runtime platform, and make the application aware of them (for example `GOMEMLIMIT`, JVM `MaxRAMPercentage`).

## Deployment and anti-patterns

- Deploy by digest (`image@sha256:...`), not by mutable tag. Use Compose for local development and small single-host deployments; use an orchestrator ([Kubernetes](kubernetes.md)) for multi-host scheduling, rollout, and self-healing.
- Anti-patterns: `latest` or other floating tags in production; running as root; shell-form `ENTRYPOINT` for a long-running process; secrets in build arguments, environment variables baked into the image, or layers; `COPY . .` without a strict `.dockerignore`; `--privileged` or a mounted Docker socket; one image per environment; writing state to the container filesystem; no health check.

## Production readiness

- [ ] Base image pinned by digest and rebuilt on a schedule; build checks enabled and passing.
- [ ] Image runs as a non-root UID with a read-only root filesystem, no added capabilities, and no privilege escalation.
- [ ] Exec-form entrypoint; `SIGTERM` handled within the grace period; health check tests the service.
- [ ] No secrets in the image or its history; vulnerability scan, SBOM, and provenance in CI.
- [ ] The same digest promoted through every environment, with CPU, memory, and PID limits set.

## Implementation example

```dockerfile
# syntax=docker/dockerfile:1
# check=error=true
FROM python:3.14-slim-trixie@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604 AS base

FROM base AS build
WORKDIR /src
COPY app/ ./app/
RUN python -m compileall -q app

FROM base AS runtime
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin app
WORKDIR /app
COPY --from=build --chown=root:root --chmod=0444 /src/app/server.py /app/server.py
USER 10001:10001
HEALTHCHECK --interval=2s --timeout=2s --start-period=5s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2)"]
ENTRYPOINT ["python", "/app/server.py"]
```

The full example and its tests are in [`examples/infrastructure/docker`](../../examples/infrastructure/README.md). Removing the `USER` line failed the non-root test.

## References

- [Docker Engine 29 release notes](https://docs.docker.com/engine/release-notes/29/) and [endoflife.date: Docker Engine](https://endoflife.date/docker-engine); checked 2026-12-07.
- [Dockerfile reference](https://docs.docker.com/reference/dockerfile/) and [build checks](https://docs.docker.com/build/checks/).
- [Building best practices](https://docs.docker.com/build/building/best-practices/) and [build secrets](https://docs.docker.com/build/building/secrets/).
- [Docker Engine security](https://docs.docker.com/engine/security/) and [rootless mode](https://docs.docker.com/engine/security/rootless/).
- [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) and [CIS Docker Benchmark](https://www.cisecurity.org/benchmark/docker).
- moby/buildkit `dockerfile/*` and docker/compose release tags, read 2026-12-07.
- Executable evidence: [infrastructure examples](../../examples/infrastructure/README.md).

## Last reviewed

2026-12-07
