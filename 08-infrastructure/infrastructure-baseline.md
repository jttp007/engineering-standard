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

## Last reviewed

2026-12-05
