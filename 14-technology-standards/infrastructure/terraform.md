---
id: technology.infrastructure.terraform
status: draft
owner: Infrastructure Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Terraform

## Version context

Pin Terraform/OpenTofu choice, CLI version, provider constraints, and module versions. Verify provider compatibility and support before upgrades.

## Architecture and structure

Partition state by ownership, environment, blast radius, and lifecycle. Keep modules cohesive and reusable only where repeated infrastructure has a stable interface. Separate root configurations for independent deployments.

## Conventions and dependencies

Commit lockfile for providers. Review module source and version. Use typed inputs, validation, outputs, naming/tagging conventions, and formatting/validation in CI. Avoid hardcoding environment-specific values into shared modules.

## Security and testing

Store remote state with encryption, locking, access control, versioning, and tested recovery. Use workload identity and least privilege. Treat plan output and state as sensitive; redact secrets and avoid storing secret values as resources when the provider allows managed secret references.

## Performance and deployment

Review plan diffs and policy checks before apply. Apply through approved pipelines with ownership and concurrency protection. Test modules with static validation and representative integration environments; do not apply speculative plans to production.

## Anti-patterns and production readiness

Avoid local production state, broad shared state, unreviewed force-unlock, provisioners for ordinary configuration, and hidden manual drift. Verify state backup, lock, provider pinning, policy, plan review, and recovery.

## References

- Terraform documentation: https://developer.hashicorp.com/terraform/docs
- Terraform state: https://developer.hashicorp.com/terraform/language/state

## Last reviewed

2026-12-05
