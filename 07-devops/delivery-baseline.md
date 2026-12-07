---
id: delivery.baseline
status: draft
owner: DevOps Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# CI/CD and delivery baseline

## Objective

Produce traceable, tested, secure artifacts from reviewed changes, and release them in small steps with a recovery path that works.

## Scope

This page is the entry point for delivery. It sets the requirements every system meets and routes to the focused standards and guides:

| Topic | Read |
| --- | --- |
| Pipeline stages, CI permissions, pinned inputs, build once, reproducible builds, provenance, SBOM, signing | [CI pipelines and supply chain](ci-and-supply-chain.md) |
| Deployment strategies, health gates, feature flags, compatibility during rollout, rollback, release records, DORA metrics | [Release and rollback](release-and-rollback.md) |
| Workflow hardening for GitHub Actions | [GitHub Actions guide](../14-technology-standards/infrastructure/github-actions.md) |
| Container images and runtime restrictions | [Docker guide](../14-technology-standards/infrastructure/docker.md) and [Kubernetes guide](../14-technology-standards/infrastructure/kubernetes.md) |
| Infrastructure as code, state, and cloud identity | [Terraform guide](../14-technology-standards/infrastructure/terraform.md) and [infrastructure baseline](../08-infrastructure/infrastructure-baseline.md) |
| Database changes during releases | [Migrations and schema evolution](../05-databases/migrations-and-schema-evolution.md) |
| Branching, commits, and review | [Git and change management](../13-git-and-workflows/git-and-change-management.md) |

Executable evidence for this section is in the [infrastructure examples](../examples/infrastructure/README.md): workflow linting, reproducible builds, provenance and SBOM checks, and a failed rollout that is stopped and rolled back on Kubernetes. This repository's own [`validate.yml`](../.github/workflows/validate.yml) applies the pipeline rules (pinned actions, read-only permissions, timeouts, checksum-verified tools).

## Requirements for every system

1. **Every change goes through the pipeline.** Formatting, linting, type checks, tests, build, and security scans run on every change, and required checks block merging. No manual builds reach production.
2. **The pipeline is protected like production.** Reviewed, code-owned pipeline configuration; least-privilege CI tokens; OpenID Connect instead of long-lived cloud keys; no secrets for untrusted code; pinned actions, images, dependencies, and tools.
3. **One artifact per commit.** Build once, store the artifact with its provenance and SBOM, and deploy the same digest to every environment.
4. **Releases are gradual and gated.** Health signals and thresholds are defined before rollout; the platform stops a rollout that does not become healthy; capacity is kept during rollout.
5. **Recovery is designed and tested.** Every release has a tested rollback for code and a plan for data and side effects that rollback cannot undo. Schema changes follow expand, migrate, contract.
6. **Everything is recorded.** Each deployment records the artifact digest, commit, approvals, and gate results, so anyone can trace a running instance back to its source and build.
7. **Delivery is measured.** Teams track the DORA metrics (change lead time, deployment frequency, failed deployment recovery time, change fail rate, and deployment rework rate) to improve their own process.

## Containers and orchestration

Use minimal trusted base images pinned by digest, non-root users, read-only filesystems where feasible, dropped capabilities, resource requests and limits, health probes with appropriate semantics, and image scanning. Kubernetes is justified when orchestration scale and operational capacity warrant it; a single host, a managed container service, or a platform-as-a-service may be simpler and safer for smaller workloads.

## GitOps and infrastructure automation

Version desired configuration, review changes, reconcile drift, and restrict deployment identities. Separate secrets from ordinary configuration, and never store plaintext credentials in GitOps repositories; use sealed or encrypted secrets or an external secret store.

## AI agent instructions

Inspect the actual pipeline and deployment conventions before proposing changes. Never claim a deployed state, trigger a production release, or roll back without explicit authorization. Report the artifacts and checks you actually observed, with their identifiers.

## Verification checklist

- [ ] Required checks enforced; pipeline configuration protected and pinned.
- [ ] Artifacts built once with provenance and SBOM; deployments reference digests.
- [ ] Health gates and progress deadlines on every rollout; rollback tested.
- [ ] Release records traceable from running instance to commit and build.
- [ ] DORA metrics tracked.

## References

- [NIST SP 800-218: Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final)
- [SLSA specification](https://slsa.dev/spec/v1.2/whats-new)
- [Kubernetes security checklist](https://kubernetes.io/docs/concepts/security/security-checklist/)
- [GitHub Actions secure use reference](https://docs.github.com/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions)
- [DORA metrics](https://dora.dev/guides/dora-metrics/history/)

## Last reviewed

2026-12-07
