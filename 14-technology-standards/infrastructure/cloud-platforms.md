---
id: technology.infrastructure.cloud-platforms
status: draft
owner: Infrastructure Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Cloud platforms: AWS, Azure, GCP, and self-hosted

## Version context

Cloud services, names, regions, quotas, and guarantees change frequently. No provider or service version is prescribed. Confirm current provider documentation, regional availability, support plan, and service-specific SLA at design and release.

## Architecture and structure

Use account/subscription/project boundaries for environment and ownership. Prefer provider-native managed identity, managed secrets, private endpoints, audit, and policy controls when they meet requirements. Design across failure domains and document provider-specific dependencies. Self-hosted deployments require an explicit owner for every platform capability.

## Conventions and dependencies

Use infrastructure as code with pinned provider plugins and reviewed modules. Keep workload roles separate by service and environment. Track quotas, region, service tier, and supported API versions. Avoid assuming similar service names imply equivalent consistency or recovery semantics.

## Provider-specific starting points

| Provider | Identity and boundary model | Common security/operations controls to evaluate |
| --- | --- | --- |
| AWS | Organizations and accounts, IAM roles, VPCs | KMS, Secrets Manager or Parameter Store, CloudTrail, CloudWatch, service control policies |
| Azure | Management groups and subscriptions, Microsoft Entra ID identities, VNets | Key Vault, Azure Monitor/Activity Log, Azure Policy, private endpoints |
| Google Cloud | Organization/folders/projects, Cloud IAM and workload identity, VPC networks | Cloud KMS, Secret Manager, Cloud Audit Logs, Organization Policy, private connectivity |
| Self-hosted | Explicit identity provider, network zones, clusters, and host ownership | Key/certificate lifecycle, central audit, patching, backup, capacity, physical and site recovery |

These are discovery prompts, not equivalent service guarantees. Check each provider's current service documentation and region-specific behavior.

## Security and testing

Use federated/short-lived identities, least privilege, organization policy, encryption/key policy, audit logs, network segmentation, and data residency controls. Test account recovery, IAM boundaries, failover, backup restoration, and provider outage procedures.

## Performance, deployment, and cost

Measure latency by region and network path. Validate autoscaling, quotas, DNS, egress cost, managed-service limits, support response, and recovery objectives. Promote immutable artifacts through environments. Set ownership tags, budgets, and alerts; include support, logs, backups, and transfer in total cost.

## Anti-patterns and production readiness

Avoid long-lived root keys, public storage by default, one shared admin identity, unreviewed console changes, single-region assumptions without explicit risk acceptance, and untested provider lock-in. Verify identity, region, network, quota, backup, DR, audit, cost, and deletion.

## References

- AWS Well-Architected: https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html
- Azure Well-Architected: https://learn.microsoft.com/azure/well-architected/
- Google Cloud Architecture Framework: https://cloud.google.com/architecture/framework
- NIST cloud computing overview: https://www.nist.gov/programs-projects/nist-cloud-computing-program-nccp

## Last reviewed

2026-12-05
