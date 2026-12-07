---
id: technology.infrastructure.github-actions
status: draft
owner: DevOps Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# GitHub Actions

## Version context

- Status on 2026-12-07 (GitHub changelog):
  - `ubuntu-latest` moved from Ubuntu 24.04 to **Ubuntu 26.04** in a rollout between 2026-10-19 and 2026-11-19. Pin `ubuntu-24.04` or `ubuntu-26.04` when a job depends on specific preinstalled tool versions, and use `-latest` only where drift is acceptable.
  - **Actions lockfiles** became generally available on 2026-10-28: `.github/workflows/actions.lock`, maintained with the `gh actions-lock` CLI extension, records the commit of every direct and transitive action (including actions used inside composite actions). A "Require lockfile" policy can enforce it.
  - **Workflow execution protections** (actor and event rules, per-workflow targeting, evaluate mode) became generally available on 2026-09-17. Since **2026-12-02**, `pull_request_target` is **blocked by default in public repositories** unless an event policy allows it.
  - Since 2025-12-08, `pull_request_target` always runs the workflow file from the default branch, and environment branch rules evaluate the executing ref.
  - Organization and enterprise policies can block specific actions and require full-SHA pinning (since 2025-08-15).
- Tested tools: actionlint 1.7.12 with ShellCheck 0.11.0, and zizmor 1.33.1 in offline mode (see [infrastructure examples](../../examples/infrastructure/README.md)). This repository's own [`validate.yml`](../../.github/workflows/validate.yml) passes both.

## Recommended architecture and structure

- Separate workflows by trust level: checks on untrusted pull-request code (no secrets, read-only token) are separate from release and deployment workflows (protected environments, required reviewers, OIDC).
- Build once, test that artifact, and promote the same artifact (image digest or checksum) to each environment; do not rebuild for production.
- Use reusable workflows (`workflow_call`) or composite actions for shared steps, pinned like any other dependency. Keep business logic in scripts in the repository, so it can be run and tested locally.

## Conventions

- Set `permissions: {}` (or `contents: read`) at the top of every workflow and grant more per job only where needed. The default `GITHUB_TOKEN` permissions for new repositories are read-only; do not rely on that for older repositories or organizations.
- Pin every third-party action to a full 40-character commit SHA with the release tag in a comment (`actions/checkout@<sha> # v7.0.1`), or use a required lockfile. Tags and branches can be moved by whoever controls the action's repository. Update pins with Dependabot or Renovate and review the diff.
- Set `timeout-minutes` on every job and a `concurrency` group where superseded runs should be cancelled.
- `actions/checkout` with `persist-credentials: false` unless a later step must push; otherwise the token stays in `.git/config` for every later step and any uploaded artifact of the workspace (zizmor's `artipacked`).
- Lint workflows in CI with actionlint (syntax, expressions, types, and ShellCheck on `run:` scripts) and zizmor (security audits).

## Dependencies and security

- **Script injection:** never put `${{ github.event.* }}` or other attacker-controlled values (pull-request titles, branch names, issue bodies, commit messages) directly into `run:` scripts or `script:` inputs. Pass them through `env:` and quote the variable (`"$PR_TITLE"`). In the example, both actionlint and zizmor (`template-injection`) report the unsafe form, and neither reports the safe one.
- **Dangerous triggers:** `pull_request_target` and `workflow_run` run with the base repository's secrets and a write-capable token. Never check out and run pull-request code in them. Use `pull_request` for untrusted code, and if a privileged follow-up is needed, pass data through artifacts and treat it as untrusted input. zizmor reports these triggers as `dangerous-triggers`.
- **Cloud credentials:** use OpenID Connect federation (`permissions: id-token: write` in the deploying job) with trust policies that pin the repository, branch or environment, and workflow, instead of long-lived cloud keys in secrets.
- Store secrets at environment scope with required reviewers for production; mask derived values with `::add-mask::`; never echo secrets or enable debug logging on workflows that hold them.
- Self-hosted runners: never attach them to public repositories, use ephemeral (just-in-time) runners, and isolate them by trust level; a job can leave processes or files behind for the next job on a persistent runner.
- A cache saved on the default branch can be restored by every branch, so any workflow that can write default-branch caches, including one that handles untrusted input, can poison later builds. Do not restore caches in release workflows, or key them so only trusted workflows write them.
- Produce artifact attestations (`actions/attest`, v4 in GitHub's current documentation; public repositories on any plan, private ones on GitHub Enterprise Cloud) for released artifacts, and verify them at deployment with `gh attestation verify` (see [vulnerability management](../../06-security/vulnerability-management.md)).

## Testing and performance

- Treat workflows as code: run actionlint and zizmor on every change to `.github/workflows`, as this repository's CI and the example's tests do. The example's `bad.yml` plants script injection, `pull_request_target`, an unpinned action, a persisted token, and `write-all`, and the tests assert each one is reported; unpinning the action in `good.yml` made zizmor fail it.
- Test release and deployment workflows in a staging environment, including failure and rollback paths, and use `workflow_dispatch` inputs for manual re-runs.
- Cache dependency downloads with the setup actions' built-in caching keyed on lock files; split long jobs and run independent jobs in parallel; use path filters only where skipped checks cannot hide a required result.

## Deployment and anti-patterns

- Deploy through protected environments with required reviewers, wait timers where useful, and branch or tag rules; deploy the artifact a previous job built and attested.
- Anti-patterns: `permissions: write-all` or no `permissions` block; actions pinned to tags or branches without a lockfile; `${{ }}` expressions inside `run:`; checking out pull-request code in `pull_request_target`; production secrets available to pull-request workflows; long-lived cloud keys; self-hosted runners on public repositories; persisted checkout credentials; jobs without timeouts; rebuilding for each environment.

## Production readiness

- [ ] Every workflow declares minimal `permissions`; production secrets live only in protected environments.
- [ ] All actions pinned by full SHA or a required lockfile, with automated, reviewed updates.
- [ ] No untrusted expressions in scripts; no pull-request code in privileged triggers; event policies reviewed.
- [ ] actionlint and zizmor run in CI on workflow changes.
- [ ] OIDC for cloud access; artifacts built once, attested, and promoted; jobs have timeouts.

## Implementation example

```yaml
on:
  pull_request:

permissions: {}

jobs:
  check:
    runs-on: ubuntu-24.04
    timeout-minutes: 10
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - name: Print the title safely
        env:
          PR_TITLE: ${{ github.event.pull_request.title }} # data, not script text
        run: |
          printf 'Checking: %s\n' "$PR_TITLE"
```

The safe and unsafe workflows and their tests are in [`examples/infrastructure/github-actions`](../../examples/infrastructure/README.md).

## References

- [GitHub Changelog: Ubuntu 26 generally available and `latest` migration](https://github.blog/changelog/2026-09-17-ubuntu-26-generally-available-and-latest-migration); checked 2026-12-07.
- [GitHub Changelog: workflow execution protections](https://github.blog/changelog/2026-09-17-workflow-execution-protections-in-github-actions-generally-available) and [`pull_request_target` blocked by default from December 2](https://github.blog/changelog/2026-11-02-pull_request_target-blocked-by-default-december-2).
- [GitHub Changelog: `pull_request_target` and environment branch protection changes](https://github.blog/changelog/2025-11-07-actions-pull_request_target-and-environment-branch-protections-changes/) and [blocking and SHA pinning policy](https://github.blog/changelog/2025-08-15-github-actions-policy-now-supports-blocking-and-sha-pinning-actions/).
- [InfoQ: GitHub Actions lockfiles generally available](https://infoq.com/news/2026/11/github-actions-lockfiles-ga).
- [Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use) and [securely using `pull_request_target`](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target).
- [Workflow syntax](https://docs.github.com/actions/writing-workflows/workflow-syntax-for-github-actions) and [OpenID Connect](https://docs.github.com/en/actions/concepts/security/openid-connect).
- [actionlint](https://github.com/rhysd/actionlint) and [zizmor audit rules](https://docs.zizmor.sh/audits/).
- Executable evidence: [infrastructure examples](../../examples/infrastructure/README.md).

## Last reviewed

2026-12-07
