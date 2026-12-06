---
id: checklist.code-review
status: current
owner: Development Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Code review checklist

- [ ] Change matches request and acceptance criteria; scope is focused.
- [ ] Data and control flow, error paths, boundaries, and state transitions are correct.
- [ ] Input validation, authorization, tenant isolation, secrets, and sensitive logging are safe.
- [ ] Concurrency, retries, idempotency, transactions, resource bounds, and cleanup are correct.
- [ ] Compatibility, schema/API/event migrations, configuration, and rollout are understood.
- [ ] Tests cover changed behavior and important negative cases.
- [ ] Relevant lint, type, build, security, or performance checks have real evidence.
- [ ] User documentation, API contract, runbook, and observability are updated as relevant.
- [ ] Findings identify a concrete scenario and impact; uncertainties are labeled.
- [ ] Remaining risks and unrun checks are visible in the handoff.

## Last reviewed

2026-12-05
