---
id: reliability.baseline
status: draft
owner: Reliability Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Reliability and SRE baseline

## Objective

Set service expectations, detect harmful change, and recover predictably.

## SLIs, SLOs, and error budgets

Choose user-centered service level indicators (SLIs), such as successful request ratio, latency distribution, freshness, or completed jobs. Define service level objectives (SLOs) over a window with a target justified by user need and operational cost. A service level agreement (SLA) is a commitment with consequences; do not call an internal SLO an SLA.

Use an error budget to balance reliability work and delivery risk only when leadership and service ownership define a policy. Do not invent a target such as 99.9% without workload, dependency, and user evidence.

## Operations

Use structured, correlated logs; metrics with bounded cardinality; distributed traces for cross-service paths; and health checks that distinguish liveness from readiness. Alerts should identify user-impacting symptoms and have an owner, severity, runbook, and actionable response. Avoid paging on every transient cause when a user-impact signal is available.

Set deadlines, cancellation, bounded retries with jitter for safe transient faults, circuit breakers or bulkheads for justified isolation, and backpressure for overload. Graceful degradation must preserve safety and data integrity.

## Recovery

Define recovery time objective and recovery point objective from business impact. Document backup, restore, regional or infrastructure failure, dependency outage, and credential compromise paths. Exercise recovery; verify restores and monitor objective compliance.

## AI agent instructions

Inspect existing SLOs, dashboards, runbooks, and alert policies before changing operations. Do not claim reliability from availability of a health endpoint alone.

## References

- Google SRE book: https://sre.google/sre-book/table-of-contents/
- OpenTelemetry documentation: https://opentelemetry.io/docs/

## Last reviewed

2026-12-05
