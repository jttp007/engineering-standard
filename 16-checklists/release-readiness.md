---
id: checklist.release-readiness
status: current
owner: Release Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Deployment and production readiness checklist

- [ ] Release artifact maps to reviewed source and trusted build provenance.
- [ ] Acceptance checks, relevant regression tests, and security gates have evidence.
- [ ] Configuration and secrets are validated, scoped, and available in the target environment.
- [ ] Database and event migrations support the rollout order and recovery plan.
- [ ] Deployment strategy, canary/health thresholds, abort owner, and rollback or forward-fix are explicit.
- [ ] Dashboards, logs, traces, alerts, SLOs, and runbooks cover the changed workflow.
- [ ] Resource quotas, capacity, dependencies, and rate limits have headroom.
- [ ] Backups and restore or disaster recovery are appropriate to change impact.
- [ ] Support, communication, and incident escalation ownership are clear.
- [ ] Residual risks and accepted exceptions have authorized owners and review dates.

## Last reviewed

2026-12-05
