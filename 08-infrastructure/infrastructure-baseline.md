---
id: infrastructure.baseline
status: draft
owner: Infrastructure Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Infrastructure and cloud baseline

## Objective

Provision secure, observable, recoverable infrastructure with clear ownership and cost boundaries.

## Requirements

Define account/project/subscription boundaries, identity, network, data classification, environments, availability zones or equivalent failure domains, backup, recovery objectives, and resource ownership. Separate production from development access. Use short-lived workload identities and least privilege where supported.

Manage repeatable infrastructure declaratively. Review plans and policy checks before applying. Avoid unmanaged manual drift. Pin provider/module versions deliberately and update them through review. Store state remotely with encryption, access control, locking, backup, and recovery procedures.

Apply infrastructure security controls at both deployment and workload boundaries:

- **Compute and containers:** Use supported, patched operating systems and minimal trusted images; verify image provenance/digests appropriate to release risk; run non-root with dropped capabilities and read-only filesystem where feasible; set CPU, memory, PID, and storage limits; restrict host mounts and container runtime sockets. Treat these as layered controls, not a substitute for application isolation.
- **Linux:** Minimize installed services and packages; use dedicated service identities, restrictive file permissions, controlled administrative access, security updates, audited configuration, and tested reboot/recovery. Follow a named distribution/vendor baseline; CIS benchmarks are optional hardening profiles whose applicability and operational effects must be assessed before adoption.
- **Cloud and IAM:** Separate environment/account/project boundaries for production. Prefer federated, short-lived workload identity; scope actions and resources narrowly; remove unused roles and credentials; monitor privileged access; use MFA and monitored break-glass for human administrators. Shared-responsibility details are service/provider-specific and must be checked in current provider documentation.
- **Network and firewall:** Document ingress/egress flows and owners. Deny unsolicited ingress and restrict egress to necessary destinations, protocols, and ports; separate admin and workload paths; use private endpoints where appropriate. Firewall rules should be narrow, reviewed, logged, owned, and time-limited when temporary. Segmentation reduces blast radius but cannot prevent abuse over an allowed path.
- **TLS and cryptography:** Require authenticated TLS on network paths; maintain certificate validation, managed private keys, expiry monitoring, and rotation. Use current standards and platform configuration (e.g. TLS 1.3, with TLS 1.2 only where compatibility requires and with approved secure suites); do not invent a cipher suite allowlist from a generic example. Do not disable certificate validation. Separate encryption keys from data and define KMS/HSM access, recovery, rotation, and destruction.
- **Infrastructure as Code:** Review source, plan, provider/module versions, state access, policy-as-code findings, drift, and resulting cloud permissions. Scan IaC for misconfiguration and secrets; scans cannot determine whether intended architecture is safe. Test reusable modules with negative policy cases. Never apply destructive or production plans without explicit human authorization.
- **Supply chain:** Pin or constrain action/module/provider/base-image versions, verify publisher and provenance, limit CI workflow permissions and build secrets, isolate untrusted pull-request execution, and preserve artifact digests/SBOM/provenance where risk requires. Protect signing credentials and release identity.
- **Storage and recovery:** Classify persistent volumes, snapshots, backups, and replicas; define encryption, access boundaries, retention, recovery and deletion. Keep backup deletion rights separated where possible and exercise restore including key recovery. “Encrypted” is not sufficient if key access and lifecycle are uncontrolled.

Keep secrets in a managed secret store or approved mechanism; inject them at runtime without placing them in source or images. Use configuration management with validation and safe defaults. Distinguish configuration from secret material.

## Cloud and self-hosted decisions

AWS, Azure, GCP, and self-hosted platforms each provide different controls and failure modes. Map requirements to current provider architecture and security documentation before choosing services. Consider shared responsibility, regional availability, identity federation, private connectivity, egress, quotas, support, portability cost, and lock-in explicitly. Do not assume service names imply equivalent guarantees across providers.

Self-hosted infrastructure requires explicit responsibility for physical access, patching, capacity, redundancy, backups, disaster recovery, monitoring, and security response. A cloud-managed service shifts some operations but does not remove application or configuration responsibilities.

## Cost and lifecycle

Tag or label ownership and environment. Set budgets and alerts, measure utilization, clean up ephemeral resources, right-size from representative use, and include data transfer, log retention, support, and backup costs. Define end-of-life and decommissioning with data retention and verified deletion.

## AI agent instructions

Read existing IaC and environment boundaries before proposing edits. Do not create cloud resources or apply infrastructure changes without explicit authorization.

## References

- AWS Well-Architected: https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html
- Azure Well-Architected Framework: https://learn.microsoft.com/azure/well-architected/
- Google Cloud Architecture Framework: https://cloud.google.com/architecture/framework
- Terraform documentation: https://developer.hashicorp.com/terraform/docs
- [CISA Secure by Design](https://www.cisa.gov/securebydesign); [NIST SP 800-207 Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final); and [RFC 9325, Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325.html), reviewed 2026-12-05.
- [Docker security](https://docs.docker.com/engine/security/), [Kubernetes security checklist](https://kubernetes.io/docs/concepts/security/security-checklist/), and [secrets management](../06-security/secrets-management.md). Provider controls are not interchangeable; use current provider-specific source for the selected service.

## Last reviewed

2026-12-05
