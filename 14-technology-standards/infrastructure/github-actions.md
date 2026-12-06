---
id: technology.infrastructure.github-actions
status: draft
owner: DevOps Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# GitHub Actions

## Version context

Pin action versions and runner images deliberately; check GitHub's current runner lifecycle and action release provenance.

## Architecture and structure

Use small reusable workflows with clear triggers and permissions. Separate validation from deployment, and restrict environment secrets to protected environments and branches.

## Conventions and dependencies

Declare least-privilege workflow and job permissions; set contents read unless a job needs more. Pin third-party actions to reviewed full commit SHAs where practical and automate controlled updates. Avoid untrusted expression data in shell commands.

## Security and testing

Protect against fork and pull-request secret exposure, script injection, cache poisoning, and artifact substitution. Use OIDC federation for cloud deployments instead of long-lived cloud keys when supported. Review marketplace actions and pin trusted sources.

## Performance and deployment

Cache only reproducible dependencies, key caches safely, upload immutable artifacts, and promote the same artifact. Set job timeouts, concurrency groups, environment approvals, and cancellation behavior intentionally.

## Anti-patterns and production readiness

Avoid write-all tokens, unpinned actions, pull-request code receiving production secrets, shared mutable release tags, and deploying unverified rebuilt artifacts. Audit permission, branch, environment, runner, and artifact chain.

## References

- GitHub Actions security hardening: https://docs.github.com/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions
- Workflow syntax: https://docs.github.com/actions/writing-workflows/workflow-syntax-for-github-actions

## Last reviewed

2026-12-05
