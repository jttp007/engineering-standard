---
id: infrastructure.baseline
status: draft
owner: Infrastructure Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Infrastructure and cloud baseline

## Objective

Provision secure, observable, recoverable infrastructure with clear ownership and cost boundaries, defined in code and rebuildable on demand.

## Scope

This page is the entry point for infrastructure. It sets the requirements every environment meets and routes to the focused standards and guides:

| Topic | Read |
| --- | --- |
| Recovery objectives, immutable backups, disaster-recovery strategies, drills | [Backup and disaster recovery](backup-and-disaster-recovery.md) |
| Where to host a site or app (Cloudflare, AWS, Google Cloud), CDN, WAF, origin protection, spending limits | [Hosting and edge](hosting-and-edge.md) |
| Accounts, organization guardrails, cloud identity, data protection, cost | [Cloud platforms guide](../14-technology-standards/infrastructure/cloud-platforms.md) |
| Infrastructure as code, state, provider pinning, module tests | [Terraform and OpenTofu guide](../14-technology-standards/infrastructure/terraform.md) |
| Container images and runtime restrictions | [Docker guide](../14-technology-standards/infrastructure/docker.md) |
| Clusters, admission policy, network policy, workload identity | [Kubernetes guide](../14-technology-standards/infrastructure/kubernetes.md) |
| Hosts, services, patching, and systemd hardening | [Linux guide](../14-technology-standards/infrastructure/linux.md) |
| Network zones, egress, TLS, timeouts | [Network baseline](../09-networking/network-baseline.md) |
| Pipelines and releases | [Delivery baseline](../07-devops/delivery-baseline.md) |
| Secrets and keys | [Secrets management](../06-security/secrets-management.md) |

Executable evidence for this section is in the [infrastructure examples](../examples/infrastructure/README.md): a hardened image, a hardened systemd unit, Kubernetes admission and network policy, and a Terraform module for storage, a GitHub OpenID Connect deploy role, and locked, cross-region backups with restore testing.

## Requirements for every environment

1. **Boundaries.** Production runs in its own accounts, projects, or subscriptions, separated from development and from security tooling (logs, audit, backups). Each boundary has an owner, a purpose, and organization-level guardrails (allowed regions, no public storage, no long-lived user keys, protected audit logs).
2. **Identity.** People sign in through single sign-on with MFA and short sessions; workloads and pipelines use short-lived, federated identities scoped to their own resources. Root or global-admin credentials are locked away, monitored, and used only through a tested break-glass procedure.
3. **Everything as code.** Networks, identities, compute, data stores, policies, and monitoring are declared in version-controlled infrastructure as code, reviewed as plans, applied from a pipeline, and checked for drift. State is remote, encrypted, locked, versioned, and access-restricted. Console changes happen only in emergencies and are reconciled afterwards.
4. **Hardened compute.** Supported, patched operating systems and minimal images pinned by digest; non-root workloads with dropped capabilities, read-only root filesystems where feasible, and resource limits; no runtime sockets or broad host mounts in workloads. These are layered controls, not a substitute for application isolation.
5. **Network.** Default-deny between zones, controlled egress, private endpoints for managed services, and TLS on every path, as set out in the [network baseline](../09-networking/network-baseline.md).
6. **Data protection.** Data classified; encryption at rest with keys whose access, rotation, recovery, and destruction are defined; private by default; backups and disaster recovery as set out in [backup and disaster recovery](backup-and-disaster-recovery.md).
7. **Observability.** Audit logs for every account delivered to a separate, write-protected log store; metrics, logs, and traces for every service; alerts routed to an owner on call.
8. **Cost and lifecycle.** Every resource is tagged with owner, environment, and cost center; budgets alert per account; ephemeral environments are deleted automatically; decommissioning includes data retention decisions and verified deletion.

## Controls by layer

- **Compute and containers:** see the [Docker](../14-technology-standards/infrastructure/docker.md) and [Kubernetes](../14-technology-standards/infrastructure/kubernetes.md) guides. Verify image provenance appropriate to release risk ([CI pipelines and supply chain](../07-devops/ci-and-supply-chain.md)); set CPU, memory, PID, and storage limits; restrict host mounts and container runtime sockets.
- **Linux hosts:** minimize installed services and packages; use dedicated service identities, restrictive file permissions, controlled administrative access (no shared accounts, no password SSH), automatic security updates with tested reboots, and audited configuration. Follow a named distribution or vendor baseline; CIS benchmarks are optional hardening profiles whose effects must be assessed before adoption.
- **Cloud and IAM:** separate boundaries for production; federated, short-lived workload identity; narrow actions and resources; remove unused roles and credentials; monitor privileged access. Shared-responsibility details are service- and provider-specific; check current provider documentation.
- **Firewalls:** document ingress and egress flows and owners; rules are narrow, reviewed, logged, owned, and time-limited when temporary. Segmentation reduces blast radius but cannot prevent abuse over an allowed path.
- **TLS and keys:** authenticated TLS everywhere, certificate automation and expiry monitoring ([TLS and certificates](../09-networking/tls-and-certificates.md)); keys separated from the data they protect, in a KMS or HSM, with defined access, rotation, recovery, and destruction. "Encrypted" is not sufficient if key access and lifecycle are uncontrolled.
- **Infrastructure as code:** review the source, the plan, provider and module versions, state access, policy findings, drift, and the resulting permissions. Scan for misconfiguration and secrets; scans cannot tell whether the intended architecture is safe. Test reusable modules, including negative cases, as the example does with `terraform test` and `expect_failures`.
- **Secrets:** in a managed secret store, injected at runtime, never in source, images, state outputs, or logs; configuration and secrets kept apart.

## Cloud and self-hosted decisions

AWS, Azure, Google Cloud, and self-hosted platforms provide different controls and failure modes. Map requirements to current provider documentation before choosing services, and consider shared responsibility, regional availability, identity federation, private connectivity, egress costs, quotas, support, portability, and lock-in explicitly. Service names do not imply equivalent guarantees across providers.

Self-hosted infrastructure needs a named owner for physical access, patching, capacity, redundancy, backups, disaster recovery, monitoring, and security response. A managed service shifts some operations to the provider but not the application's or configuration's security.

## AI agent instructions

Read the existing infrastructure code, environment boundaries, and state configuration before proposing changes. Never create cloud resources, apply plans, change IAM, delete data, or change backup retention or locks without explicit authorization. State the blast radius and rollback path of each proposed change, and report plan output as observed.

## Verification checklist

- [ ] Production isolated in its own accounts or projects, with guardrails and owners.
- [ ] SSO with MFA for people; short-lived federated identities for workloads and pipelines; break-glass tested.
- [ ] All infrastructure in code with reviewed plans, protected state, and drift detection.
- [ ] Compute hardened and patched; network default-deny with controlled egress; TLS everywhere.
- [ ] Data classified and encrypted with controlled keys; immutable, cross-region backups; restores and DR drills measured.
- [ ] Audit logs protected; alerts owned; tags, budgets, and decommissioning in place.

## References

- [AWS Well-Architected Framework](https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html)
- [Azure Well-Architected Framework](https://learn.microsoft.com/azure/well-architected/)
- [Google Cloud Well-Architected Framework](https://cloud.google.com/architecture/framework)
- [NIST SP 800-207: Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final)
- [CISA Secure by Design](https://www.cisa.gov/securebydesign)
- [Kubernetes security checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) and [Docker Engine security](https://docs.docker.com/engine/security/)
- [Terraform documentation](https://developer.hashicorp.com/terraform/docs)

## Last reviewed

2026-12-07
