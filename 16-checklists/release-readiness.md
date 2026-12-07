---
id: checklist.release-readiness
status: current
owner: Release Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Deployment and production readiness checklist

## Purpose and use

Use this checklist before a change reaches production users: a new service, a release with a schema or contract change, a new background job or schedule, or any change the [release and rollback standard](../07-devops/release-and-rollback.md) classes as high risk. Routine low-risk changes that pass automated gates need only rows 1, 2, 7, 8, and 14, which the pipeline should record by itself.

A checked box is not proof. For each row, attach the evidence named, or mark it not applicable with a one-line reason. The last column names the standard that holds the rule and, where one exists, the repository example whose tests show the rule working. Those examples run in CI on throwaway infrastructure; they show the technique, not that your release meets it.

## Approval by risk

| Risk | Typical changes | Approval and timing |
| --- | --- | --- |
| Low | Code behind existing contracts, configuration within validated ranges, dependency patch updates. | Automated gates only; deploy any time people are available to watch. |
| Medium | New endpoints or job types, additive schema changes, new dependencies, capacity changes. | One reviewer outside the author; deploy in working hours with the owner on call. |
| High | Contract-breaking or contract-removing changes, schema contraction or data rewrite, authentication, authorization, payments, infrastructure, first release of a service. | Named approver; a release window with the owner and on-call present; an explicit rollback decision point and abort owner written down before starting. |

## Checks

| # | Check | Evidence to attach | Standard and tested example |
| --- | --- | --- | --- |
| 1 | The artifact is built once from reviewed source, identified by digest, and promoted unchanged; its provenance names the commit and builder, and an SBOM exists. | Digest; provenance and SBOM, or the pipeline's verification output. | [CI and supply chain](../07-devops/ci-and-supply-chain.md); the [infrastructure example](../examples/infrastructure/README.md) checks reproducible digests, SLSA v1 provenance, and SBOM contents (signing and promotion are not exercised). |
| 2 | Required checks passed on the exact commit being released; any skipped check is listed with a reason. | CI run link for the commit; list of skipped checks. | [Testing strategy](../10-testing-and-quality/testing-strategy.md) |
| 3 | Security review is done for security-sensitive changes: no open CRITICAL finding, every HIGH finding fixed or accepted with an owner and expiry; new and updated dependencies have no unaccepted known-exploited vulnerability. | Completed [security review checklist](security-review.md); vulnerability triage result. | [Vulnerability management](../06-security/vulnerability-management.md); the [vulnerability triage example](../examples/vulnerability-triage/README.md) |
| 4 | Configuration and secrets exist in the target environment, are validated at startup, fail closed when missing, and are scoped to this service. | Startup log or check showing validation; secret references (never values). | [Secrets management](../06-security/secrets-management.md), [backend baseline](../04-backend/backend-baseline.md) |
| 5 | Schema and data changes follow expand, migrate, contract, with each step released separately; the running and the new version both work against the schema during rollout; lock time and data volume were checked on a representative copy. | Migration plan with step order; test on a representative engine; lock and duration estimate. | [Migrations and schema evolution](../05-databases/migrations-and-schema-evolution.md); the [database engines example](../examples/database-engines/README.md) runs expand-backfill-contract on SQLite and the published migration SQL on PostgreSQL 19. |
| 6 | API, event, and job payload changes are compatible in the direction that matters: consumers of the old shape keep working; removals wait until no consumer reads the field. | Contract test results; consumer inventory for removed fields. | [API design](../04-backend/api-design.md); the [testing example](../examples/testing/README.md) checks consumer contracts and direction-dependent compatibility. |
| 7 | The rollout strategy, health gates (metrics, comparison, thresholds, observation time per step), progress deadline, and abort owner are written down, and the platform stops a rollout that fails its gates by itself. | Rollout configuration; gate definitions; name of the abort owner. | [Release and rollback](../07-devops/release-and-rollback.md); the infrastructure example's rollout test stops a never-ready version at one surge pod with `ProgressDeadlineExceeded` while the old pods keep serving. |
| 8 | Rollback to the previous digest has been exercised for this service, and data or side effects that rollback cannot undo have a forward-fix or restore plan. | Date and result of the last rollback exercise; forward-fix plan for data. | [Release and rollback](../07-devops/release-and-rollback.md); the same rollout test restores the previous version with `rollout undo`. |
| 9 | Dashboards, logs, traces, and SLO burn-rate alerts cover the changed workflow; new metrics have bounded attributes; the runbook is updated. | Dashboard and alert links; sample correlated log and trace; runbook diff. | [Observability](../04-backend/observability.md), [SLOs and alerting](../12-reliability-and-sre/slos-and-alerting.md); the [observability](../examples/observability/README.md) and [reliability](../examples/reliability/README.md) examples |
| 10 | Capacity, quotas, rate limits, connection budgets, and dependency limits have headroom for the expected load plus the loss of one zone; overload protection is in place for new endpoints. | Capacity estimate or load-test result; quota and limit settings. | [Capacity planning](../11-performance-and-scaling/capacity-planning.md), [overload and graceful degradation](../12-reliability-and-sre/overload-and-degradation.md); the [performance](../examples/performance/README.md) and reliability examples |
| 11 | New job types and schedules have an owner, a deduplication key, retry classification, attempt and age limits, a dead-letter owner, and a named time zone with daylight-saving and missed-run behavior. | Job contract; dead-letter alert; schedule definition. | [Background processing](../04-backend/background-processing.md); the [background-job example](../examples/background-jobs/README.md) |
| 12 | For changes that rewrite or delete data, a backup newer than the change exists and a restore of that kind of data has been tested within the recovery objectives. | Backup timestamp; date and result of the last restore test. | [Backup and disaster recovery](../08-infrastructure/backup-and-disaster-recovery.md); the infrastructure example checks backup plan configuration only (no restore runs). |
| 13 | On-call, support, and stakeholders know the release window and what changes for users; incident escalation and communication owners are named. | Release announcement; on-call acknowledgement. | [Incident management](../12-reliability-and-sre/incident-management.md) |
| 14 | The release is recorded: digest, commit, change description, approvals, stage start and end times, and gate results. | Release record (template below), linked from the pull request or change request. | [Release and rollback](../07-devops/release-and-rollback.md) |
| 15 | Residual risks and accepted exceptions have an authorized owner and an expiry or review date. | Risk register entries. | [Vulnerability management](../06-security/vulnerability-management.md) |
| 16 | After release, synthetic checks and real-user signals confirm the change works, and the release is declared complete or rolled back by a named person. | Post-release check results; completion note. | [Release and rollback](../07-devops/release-and-rollback.md) |

## Release record template

```yaml
release: orders-api 2026.12.07-1
artifact: registry.example.com/orders-api@sha256:<digest>
commit: <full commit sha>
change: <pull request or change request link>
risk: high          # low | medium | high
approved_by: <name>  # required for high
abort_owner: <name>
gates:
  - stage: canary 5 %
    started: 2026-12-07T14:02Z
    ended: 2026-12-07T14:32Z
    checks: {error_rate: pass, p99_latency: pass, checkout_success: pass}
  - stage: 100 %
    started: 2026-12-07T14:35Z
    ended: 2026-12-07T15:05Z
    checks: {error_rate: pass, p99_latency: pass}
rollback_tested: 2026-11-28
migrations: expand step 1 of 3 (contract scheduled after all readers upgrade)
result: complete     # complete | rolled back | forward-fixed
```

## Last reviewed

2026-12-07. Rows map to the release and rollback, CI and supply chain, migrations, observability, background processing, and backup standards as rewritten through 2026-12-07; the tested-example notes were checked against each example's README on that date. No end-to-end release of one service through every row has been exercised.
