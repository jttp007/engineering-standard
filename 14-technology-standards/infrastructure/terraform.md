---
id: technology.infrastructure.terraform
status: draft
owner: Infrastructure Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Terraform and OpenTofu

## Version context

- Status on 2026-12-07 (releases.hashicorp.com and the OpenTofu repository): **Terraform 1.17.3** is the latest release, and **OpenTofu 1.13.11** is the latest OpenTofu release. Terraform has used the Business Source License since 1.6 (2023); OpenTofu is the MPL-licensed fork under the Linux Foundation. Configurations written for one usually work with the other, but features have diverged (for example OpenTofu's client-side state encryption), so choose one per repository and test with it.
- Providers version separately from the CLI: on 2026-12-07 the AWS provider was 6.75.0, the Google provider 8.12.0, and the AzureRM provider 5.16.0. Major provider versions contain breaking changes; read the upgrade guide before raising a major constraint.
- Pin the CLI version in CI and in `required_version`, constrain providers with `~>` (for example `~> 6.0`), and commit `.terraform.lock.hcl` with hashes for every platform your team and CI use.
- Tested: Terraform 1.17.3 with the AWS provider 6.75.0, using `terraform test` with a mocked provider, so no cloud account is needed (see [infrastructure examples](../../examples/infrastructure/README.md)).

## Recommended architecture and structure

- Split state by ownership, environment, and blast radius: a network stack, a data stack, and per-service stacks, each with its own state and pipeline. One giant state makes every plan slow and every mistake large.
- Root modules describe deployments (one per environment or stack); child modules are reusable building blocks with a small, typed interface. Pin module sources to versions or commit SHAs, and avoid deep module nesting.
- Remote state with locking, encryption, versioning, and restricted access: for example S3 with native lock files (`use_lockfile = true`), Google Cloud Storage, Azure Storage, or HCP Terraform. Treat state as sensitive, because it contains every attribute of every resource, including generated secrets.
- Prefer separate state per environment over workspaces when environments differ in access control or approval.

## Conventions

- Typed variables with `description` and `validation` blocks that reject unsafe input early. The example rejects a GitHub repository of `acme/*`, which would let every repository in an organization assume the deploy role, and requires `owner` and `cost-center` tags.
- Use `jsonencode()` (or the provider's policy-document data source) for policies instead of heredoc JSON, so policies are valid by construction and can be inspected in tests.
- Use `moved`, `import`, and `removed` blocks for refactors, imports, and deliberate removals instead of manual state commands. Add `prevent_destroy` lifecycle rules to resources whose loss is unrecoverable.
- Run `terraform fmt -check -recursive` and `terraform validate` in CI; add TFLint with the provider's ruleset for provider-specific mistakes.

## Dependencies and security

- Run Terraform in CI with short-lived credentials from OpenID Connect (GitHub Actions to AWS, Google, or Azure), not long-lived access keys. The example's deploy role trusts exactly one repository and environment (`StringEquals` on the token's `sub` and `aud`); changing it to `StringLike` failed a test.
- Least privilege for the identities Terraform creates and for Terraform itself: separate plan (read-only) and apply roles, apply only from the protected branch, and require review of the plan.
- Never put secret values in variables files, outputs, or Git. Mark variables and outputs `sensitive = true`, prefer resources that generate and store secrets in a secret manager, and use write-only (ephemeral) arguments where the provider supports them so values never reach state.
- Scan configurations and plans with a policy tool (OPA/Conftest, Checkov, Trivy, or HCP Terraform policy sets) for rules your tests do not cover, and review provider and module changes like code dependencies.

## Testing and performance

- Write `terraform test` files (`*.tftest.hcl`) with `mock_provider` blocks for fast, offline unit tests of module logic: the example asserts that the bucket blocks public access, disables ACLs, enables versioning and KMS encryption with key rotation, denies plain-HTTP requests, and that the deploy role grants named actions only. Use `expect_failures` to test that validations reject bad input.
- Mocked tests check what the configuration asks for, not what the cloud does with it. Add integration tests that apply to a sandbox account (with `command = apply` and real providers, or Terratest) for behavior that matters, and destroy afterwards.
- Make tests fail when they should: in the example, turning `restrict_public_buckets` off, widening the role policy to `s3:*`, and allowing `*` in the repository validation each failed a test.
- Keep plans fast by keeping states small; use `-target` only for emergencies, never as a workflow.

## Deployment and anti-patterns

- Pipeline: format and validate, test, plan on pull requests with the plan posted for review, apply the reviewed plan file from the main branch through a protected environment, then detect drift on a schedule (`terraform plan -detailed-exitcode`).
- Anti-patterns: local state for shared infrastructure; one state for everything; unpinned providers or modules; no lock file; long-lived cloud keys in CI; `*` in IAM actions or trust conditions; secrets in `.tfvars` or outputs; applying without a reviewed plan; console changes that drift from code; provisioners for configuration management; `force_destroy` on data buckets.

## Production readiness

- [ ] CLI and providers pinned; lock file committed with hashes for all platforms used.
- [ ] Remote state encrypted, locked, versioned, access-restricted, and its recovery tested.
- [ ] Variables validated; policies built with `jsonencode`; `prevent_destroy` on critical resources.
- [ ] CI uses OIDC with separate plan and apply roles; applies only reviewed plans from protected branches.
- [ ] Module tests (mocked) and sandbox integration tests pass; policy scanning and drift detection in place.

## Implementation example

```hcl
variable "github_repository" {
  type = string
  validation {
    # No wildcards: "acme/*" would let every repository in the organization deploy.
    condition     = can(regex("^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", var.github_repository))
    error_message = "github_repository must be exactly owner/name, without wildcards."
  }
}

resource "aws_iam_role" "deploy" {
  name = "${var.name}-deploy"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = aws_iam_openid_connect_provider.github.arn }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = "repo:${var.github_repository}:environment:${var.github_environment}"
        }
      }
    }]
  })
}
```

The module, its lock file, and 13 `terraform test` runs (including locked, cross-region backups; see [backup and disaster recovery](../../08-infrastructure/backup-and-disaster-recovery.md)) are in [`examples/infrastructure/terraform`](../../examples/infrastructure/README.md). A second module, [`examples/infrastructure/terraform-dns`](../../examples/infrastructure/terraform-dns/main.tf), has 11 more runs for a locked, DNSSEC-signed Route 53 domain (see [domains and DNS](../../09-networking/domains-and-dns.md)); it shows how to test JSON policy conditions by selecting statements by `Sid`, because HCL's `&&` does not short-circuit and an `anytrue` over every statement fails on attributes that only some statements have. A third, [`examples/infrastructure/terraform-site`](../../examples/infrastructure/terraform-site/main.tf), has 9 runs for a CloudFront static site (see [hosting and edge](../../08-infrastructure/hosting-and-edge.md)); it keys `for_each` by configured values, because keys taken from attributes known only after apply cannot be planned.

## References

- [Terraform releases](https://releases.hashicorp.com/terraform/) and [OpenTofu releases](https://github.com/opentofu/opentofu/releases); checked 2026-12-07.
- [Terraform tests and mock providers](https://developer.hashicorp.com/terraform/language/tests/mocking) and [`terraform test`](https://developer.hashicorp.com/terraform/cli/commands/test).
- [Dependency lock file](https://developer.hashicorp.com/terraform/language/files/dependency-lock) and [input variable validation](https://developer.hashicorp.com/terraform/language/values/variables#custom-validation-rules).
- [S3 backend (state locking with lock files)](https://developer.hashicorp.com/terraform/language/backend/s3) and [sensitive data in state](https://developer.hashicorp.com/terraform/language/state/sensitive-data).
- [GitHub: configuring OpenID Connect in Amazon Web Services](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws).
- [OpenTofu state encryption](https://opentofu.org/docs/language/state/encryption/).
- Executable evidence: [infrastructure examples](../../examples/infrastructure/README.md).

## Last reviewed

2026-12-07
