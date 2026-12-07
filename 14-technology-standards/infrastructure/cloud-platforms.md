---
id: technology.infrastructure.cloud-platforms
status: draft
owner: Infrastructure Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Cloud platforms: AWS, Azure, GCP, and self-hosted

## Version context

- Cloud services have no single version: individual services, APIs, regions, quotas, and defaults change continuously. Pin what you can (Terraform provider versions, API versions, SDK versions, managed runtime and database versions), record the date you verified a behavior, and re-check before relying on it.
- Defaults have moved towards secure-by-default, which matters for older accounts and copied templates:
  - **AWS:** new S3 buckets have Block Public Access on and ACLs disabled (since April 2023), and objects are encrypted with SSE-S3 by default (since January 2023).
  - **Google Cloud:** organizations created after May 2024 get secure-by-default organization policies, including public access prevention and uniform bucket-level access on storage and no service-account key creation.
  - **Azure:** new storage accounts disallow anonymous blob access by default (since late 2023).
  - All three now require multi-factor authentication for privileged human sign-in.

  Older accounts and organizations keep their old settings until you change them.
- Infrastructure-as-code providers on 2026-12-07: AWS 6.75.0, Google 8.12.0, AzureRM 5.16.0 (see the [Terraform guide](terraform.md)).
- Tested: an AWS module (private, encrypted, versioned artifact bucket and a GitHub OIDC deploy role) with `terraform test` against a mocked provider (see [infrastructure examples](../../examples/infrastructure/README.md)). Nothing was applied to a real account; provider-side behavior is documented from provider sources, not observed.

## Recommended architecture and structure

- **Account boundaries are the strongest isolation unit.** Use AWS Organizations accounts, Google Cloud projects under folders, or Azure subscriptions under management groups, separated by environment and by workload or team. Keep production, non-production, security tooling (logs, audit), and shared networking in separate accounts or projects.
- Apply guardrails at the organization level: AWS service control policies and resource control policies, Google Cloud organization policies, Azure Policy. Typical guardrails: allowed regions, no public storage, no long-lived user keys, required encryption and tags, and protection of the audit trail.
- Design for failure domains: spread across availability zones by default, and decide deliberately about multi-region (cost and complexity against the recovery objectives in [reliability](../../12-reliability-and-sre/reliability-baseline.md)).
- Prefer managed services where they meet requirements, and record each provider-specific dependency so lock-in is a known cost, not a surprise. Self-hosted platforms need a named owner for every capability the cloud would otherwise provide (patching, backups, identity, capacity, physical security).

## Conventions

- Everything through infrastructure as code with reviewed changes; console changes only in break-glass situations, recorded and reconciled afterwards.
- Naming and tagging conventions enforced by policy (owner, cost center, environment, data classification); the example's module refuses to plan without `owner` and `cost-center` tags.
- One identity per workload, scoped to its own resources; one deploy identity per pipeline and environment.

## Dependencies and security

- **Human access:** single sign-on from the company identity provider (AWS IAM Identity Center, Google Cloud Identity or Workspace, Microsoft Entra ID) with MFA, short sessions, and role-based access. Lock away root or global-admin credentials with hardware MFA, monitor their use, and keep a tested break-glass procedure.
- **Workload and pipeline access:** no long-lived access keys. Use instance or workload identities (IAM roles, service accounts with workload identity, managed identities) and OpenID Connect federation for CI. Trust conditions must be exact: the example's role trusts one repository and one environment, and its tests fail if the condition becomes a wildcard or the repository input contains `*`.
- **Least privilege:** grant named actions on named resources; the example's deploy policy allows `s3:GetObject`, `s3:PutObject`, `kms:Decrypt`, and `kms:GenerateDataKey` on its own bucket and key, and a test fails on any wildcard action. Review unused permissions with the provider's access analyzer tools.
- **Data protection:** private by default (public access blocks or prevention policies at account and resource level), encryption with customer-managed keys where you need key control or separation of duties, key rotation, TLS-only access (the example's bucket policy denies `aws:SecureTransport = false`), versioning or backups with deletion protection, and data residency through allowed-region policies.
- **Network:** private subnets for workloads, controlled egress (NAT with filtering or egress proxies), private endpoints for managed services, and security groups or firewall rules that reference identities or tags rather than broad address ranges.
- **Detection:** organization-wide audit logs (AWS CloudTrail, Google Cloud Audit Logs, Azure Activity Log) delivered to a separate, write-protected logging account, plus the provider's threat detection (GuardDuty, Security Command Center, Defender for Cloud) routed to on-call.

## Testing and performance

- Test infrastructure code without a cloud account first (mocked `terraform test`, policy scans), then in a sandbox account with real applies for behavior that depends on the provider: IAM evaluation, network reachability, encryption enforcement. Destroy sandbox resources automatically.
- Test the procedures you will need under stress: restoring from backup, recovering a deleted account or project, rotating a compromised credential, failing over a region, and running with a provider service degraded.
- Measure latency per region and network path, know your quotas and request increases before launches, and load-test autoscaling with realistic start-up times.

## Deployment and cost

- Promote the same immutable artifacts through accounts or projects; keep environment differences in configuration, not code.
- Budgets with alerts per account, cost allocation by tags, and regular review of the largest items: data transfer (especially egress and cross-zone traffic), idle resources, over-provisioned databases, log volume, and snapshots. Commitments (savings plans, committed-use discounts, reservations) only for stable baseline usage.
- Domains and public DNS (registrar lock, DNSSEC, CAA, dangling records) are in [domains and DNS](../../09-networking/domains-and-dns.md), with a tested Route 53 module in [`examples/infrastructure/terraform-dns`](../../examples/infrastructure/terraform-dns/main.tf); mail records are in [email domain authentication](../../09-networking/email-domain-authentication.md). Hosting and edge choices on Cloudflare, AWS, and Google Cloud are in [hosting and edge](../../08-infrastructure/hosting-and-edge.md), with a tested AWS static site module in [`examples/infrastructure/terraform-site`](../../examples/infrastructure/terraform-site/main.tf). Payment workloads follow [payment integration](../../04-backend/payment-integration.md) and [payment card security](../../06-security/payment-card-security.md); keep card data out of cloud accounts by using the provider's hosted fields or pages.

## Anti-patterns and production readiness

Anti-patterns: one account for everything; daily use of root or global admin; long-lived access keys in CI or on laptops; wildcard IAM actions or trust conditions; public buckets or snapshots; audit logs that the audited account can delete; single-zone production without an accepted risk; console-only changes; no budgets or tags; untested restores.

- [ ] Separate accounts or projects per environment and workload, under organization guardrails.
- [ ] SSO with MFA for people; federated, short-lived credentials for workloads and CI; no long-lived keys.
- [ ] Least-privilege policies on named resources; storage private, encrypted, versioned, and TLS-only.
- [ ] Organization-wide audit logs in a protected account; threat detection routed to on-call.
- [ ] Multi-zone deployment, tested restores and recovery runbooks; budgets, tags, and quota tracking in place.

## Provider-specific starting points

| Provider | Identity and boundary model | Common security and operations controls |
| --- | --- | --- |
| AWS | Organizations and accounts, IAM Identity Center, IAM roles, VPCs | SCPs and RCPs, KMS, Secrets Manager, CloudTrail organization trail, GuardDuty, Config, S3 Block Public Access |
| Azure | Management groups and subscriptions, Microsoft Entra ID, managed identities, VNets | Azure Policy, Key Vault, Activity Log and Azure Monitor, Defender for Cloud, private endpoints |
| Google Cloud | Organization, folders, projects, Cloud IAM, workload identity federation, VPC networks | Organization policies, Cloud KMS, Secret Manager, Cloud Audit Logs, Security Command Center, VPC Service Controls |
| Self-hosted | Explicit identity provider, network zones, clusters, and host ownership | Key and certificate lifecycle, central audit, patching, backup, capacity, physical and site recovery |

Similar service names do not mean equivalent guarantees; check each service's consistency, durability, and recovery semantics in its own documentation.

## Implementation example

```hcl
resource "aws_s3_bucket_public_access_block" "artifacts" {
  bucket                  = aws_s3_bucket.artifacts.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_policy" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "DenyInsecureTransport"
      Effect    = "Deny"
      Principal = "*"
      Action    = "s3:*"
      Resource  = [aws_s3_bucket.artifacts.arn, "${aws_s3_bucket.artifacts.arn}/*"]
      Condition = { Bool = { "aws:SecureTransport" = "false" } }
    }]
  })
}
```

The full module (KMS key, versioning, ownership controls, OIDC deploy role) and its tests are in [`examples/infrastructure/terraform`](../../examples/infrastructure/README.md).

## References

- [AWS Well-Architected Framework](https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html), [Azure Well-Architected Framework](https://learn.microsoft.com/azure/well-architected/), and [Google Cloud Architecture Framework](https://cloud.google.com/architecture/framework); checked 2026-12-07.
- [Amazon S3: default Block Public Access and disabled ACLs for new buckets](https://aws.amazon.com/about-aws/whats-new/2022/12/amazon-s3-automatically-enable-block-public-access-disable-access-control-lists-buckets-april-2023/) and [default encryption](https://docs.aws.amazon.com/AmazonS3/latest/userguide/default-encryption-faq.html).
- [Google Cloud: secure-by-default organization policies](https://cloud.google.com/resource-manager/docs/secure-by-default-organizations).
- [Azure Storage: prevent anonymous read access](https://learn.microsoft.com/azure/storage/blobs/anonymous-read-access-prevent).
- [AWS IAM security best practices](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html) and [GitHub: OpenID Connect](https://docs.github.com/en/actions/concepts/security/openid-connect).
- [CIS Benchmarks for AWS, Azure, and Google Cloud](https://www.cisecurity.org/cis-benchmarks) and [NIST SP 800-210, General Access Control Guidance for Cloud Systems](https://csrc.nist.gov/pubs/sp/800/210/final).
- Executable evidence: [infrastructure examples](../../examples/infrastructure/README.md).

## Last reviewed

2026-12-07
