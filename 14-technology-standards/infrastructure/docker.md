---
id: technology.infrastructure.docker
status: draft
owner: Infrastructure Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Docker

## Version context

Pin Dockerfile frontend syntax, base image digest or controlled tag policy, builder, and runtime platform; check Docker and base-image support before upgrades.

## Architecture and structure

Use multi-stage builds to separate build toolchain from runtime. Keep build context narrow with .dockerignore. Run one primary service per container unless a process supervisor and lifecycle are explicitly designed.

## Conventions and dependencies

Use trusted minimal base images, deterministic package inputs, non-root USER, explicit working directory, and clear entrypoint/CMD semantics. Keep build arguments free of secrets; use supported secret mounts.

## Security and testing

Scan images and dependencies, drop capabilities, use read-only root filesystem where possible, avoid privileged mode, and sign/verify artifacts where supported. Test image startup, health, signal delivery, permissions, and read-only operation.

## Performance and deployment

Layer for cache efficiency without hiding stale dependencies. Set CPU, memory, PID, and storage limits in the runtime platform. Emit logs to standard streams and implement graceful shutdown.

## Anti-patterns and production readiness

Avoid latest-only production bases, root by default, secrets in ARG/ENV or layers, docker.sock exposure, and unpinned downloads. Verify provenance, digest, vulnerability disposition, non-root behavior, and runtime limits.

## References

- Docker build best practices: https://docs.docker.com/build/building/best-practices/
- Docker security: https://docs.docker.com/engine/security/

## Last reviewed

2026-12-05
