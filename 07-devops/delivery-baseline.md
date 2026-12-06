---
id: delivery.baseline
status: draft
owner: DevOps Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# CI/CD and delivery baseline

## Objective

Produce traceable, tested, secure artifacts and release them with a controlled recovery path.

## Continuous integration

Use a reproducible pipeline that checks formatting, linting, type safety where available, unit and integration tests, build, dependency and secret risk, and artifact creation. Require human review appropriate to risk. Protect the default branch and CI configuration. Scope workflow permissions narrowly, pin third-party actions or plugins to reviewed immutable references where the platform supports it, and protect signing credentials.

Build once and promote the same immutable artifact through environments. Record source revision, dependency inputs, build identity, artifact digest, and provenance where supported. Restrict artifact publication and deployment to trusted workflows.

## Deployment

Choose rolling, blue-green, canary, or staged release according to service topology and ability to compare health. Define success and abort thresholds, monitoring, rollback or forward-fix strategy, and migration compatibility before rollout. Database changes should use expand-migrate-contract when old and new application versions overlap.

Treat rollback as restoring service behavior, not necessarily undoing a destructive schema/data migration. Keep backups and recovery procedures current. Do not expose secrets in build logs or image layers.

## Containers and orchestration

Use minimal trusted base images, pinned digests for controlled production builds, non-root users, read-only filesystems where feasible, dropped capabilities, resource limits, health probes with appropriate semantics, and image scanning. Kubernetes is justified when orchestration scale and operational capacity warrant it; a single host or managed platform may be simpler and safer for smaller workloads.

## GitOps and infrastructure automation

Version desired configuration, review changes, reconcile drift, and restrict deployment identities. Separate secrets from ordinary configuration. Do not store plaintext credentials in GitOps manifests.

## AI agent instructions

Inspect actual pipeline and deployment conventions. Never claim deployed state or trigger production release unless explicitly authorized. Report artifacts and checks actually observed.

## References

- NIST SSDF: https://csrc.nist.gov/pubs/sp/800/218/final
- SLSA framework: https://slsa.dev/
- Kubernetes security checklist: https://kubernetes.io/docs/concepts/security/security-checklist/
- GitHub Actions security hardening: https://docs.github.com/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions

## Last reviewed

2026-12-05
