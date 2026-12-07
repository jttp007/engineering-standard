---
id: reliability.baseline
status: draft
owner: Reliability Engineering
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Reliability and SRE baseline

## Objective

Set service expectations that users and the business agree with, detect when they are at risk, keep serving under overload and partial failure, and recover predictably. This page is the entry point for the reliability section: it states the baseline every production service meets and routes to the detailed standards.

## Scope

Applies to every service, job, and pipeline that users or other systems depend on. It covers service level objectives and alerting, overload and degradation, health and shutdown behavior, recovery objectives, and operational readiness. Detailed rules live in the pages listed under [Where the rules are](#where-the-rules-are).

## Current context (checked 2026-12-07)

- The multiwindow, multi-burn-rate alerting method from Google's SRE Workbook remains the common default for SLO alerts, and tools such as Sloth generate it from short SLO definitions ([SLOs and alerting](slos-and-alerting.md)).
- OpenTelemetry's `http.server.request.duration` is a stable histogram with recommended bucket boundaries (semantic conventions 1.45.0), and Prometheus native histograms are stable since 3.8.0, which makes latency SLIs portable across tools.
- Kubernetes keeps terminating pods out of load balancing only after endpoint changes propagate, so graceful shutdown still needs an application or `preStop` delay ([overload and graceful degradation](overload-and-degradation.md)).

## Engineering principles

- **Reliability is defined by users.** Measure success and latency as users experience them; a green health check is not evidence that user requests succeed.
- **Targets are decisions, not wishes.** An SLO has a reason, an owner, and a policy for what happens when it is missed. Do not invent a target such as 99.9 % without workload, dependency, and user evidence.
- **Failure is normal.** Dependencies fail, traffic spikes, deployments go wrong. Design so that partial failure leads to partial, deliberate degradation, not collapse.
- **Bounded, observable, rehearsed.** Every queue, retry, and wait has a limit; every limit is visible in metrics; every recovery path has been exercised.

## Requirements

1. **SLOs.** Each user-facing service has one to three SLOs with written SLI definitions, a window, a rationale, an owner, and an error budget policy agreed by the people who decide on releases ([SLOs and alerting](slos-and-alerting.md)).
2. **Alerting.** Pages come from SLO burn-rate rules with two windows and go to an on-call rotation with a runbook; slow burns and cause-based signals open tickets. Alert rules are code, tested, and reviewed quarterly.
3. **Timeouts and retries.** Every network call has a timeout and inherits a deadline; retries are bounded, jittered, budgeted, and limited to one layer ([timeouts, retries, and load balancing](../09-networking/timeouts-retries-and-load-balancing.md)).
4. **Overload protection.** Servers bound in-flight work and queue time, reject excess early with 503 or 429, skip work whose deadline has passed, protect health checks, and have tested degraded modes and per-dependency circuit breakers ([overload and graceful degradation](overload-and-degradation.md)).
5. **Health and shutdown.** Liveness checks only the process; readiness checks only the instance and fails while starting and draining; shutdown waits out load-balancer deregistration and drains within a grace period ([overload and graceful degradation](overload-and-degradation.md), [Kubernetes](../14-technology-standards/infrastructure/kubernetes.md)).
6. **Observability.** Structured, correlated logs; metrics with bounded cardinality, including latency histograms and saturation signals; traces across service boundaries ([observability](../04-backend/observability.md)).
7. **Recovery objectives.** Recovery time and recovery point objectives come from business impact; backups are restored in tests; region, dependency, and credential-compromise scenarios have documented and exercised procedures ([backup and disaster recovery](../08-infrastructure/backup-and-disaster-recovery.md)).
8. **Incidents.** Incidents follow a defined response with roles, communication, and blameless postmortems whose action items are tracked to completion ([incident management](incident-management.md)).
9. **Change safety.** Production changes roll out progressively with health gates and a tested rollback, and risky changes wait when the error budget is spent.
10. **Operational readiness.** Before launch, a service has an owner and on-call rotation, SLOs and alerts, runbooks, dashboards, capacity tested past its expected peak, and a recovery procedure that has been run at least once.

## Where the rules are

| Topic | Standard | Tested example |
| --- | --- | --- |
| SLIs, SLOs, error budgets, burn-rate alerts, latency SLIs | [SLOs and alerting](slos-and-alerting.md) | [`examples/reliability`](../examples/reliability/README.md) (`rel/slo.py`) |
| Load shedding, admission control, deadlines, circuit breakers, degraded modes, health endpoints, graceful shutdown | [Overload and graceful degradation](overload-and-degradation.md) | [`examples/reliability`](../examples/reliability/README.md) (`rel/simulation.py`, `rel/overload.py`, `rel/server.py`) |
| Client timeouts, retries, backoff, load balancing | [Timeouts, retries, and load balancing](../09-networking/timeouts-retries-and-load-balancing.md) | [`examples/networking`](../examples/networking/README.md) |
| Logs, metrics, traces | [Observability](../04-backend/observability.md) | |
| Backups, restores, disaster recovery | [Backup and disaster recovery](../08-infrastructure/backup-and-disaster-recovery.md) | |
| Incident response and postmortems | [Incident management](incident-management.md) | |
| Probes, disruption budgets, rollouts on Kubernetes | [Kubernetes](../14-technology-standards/infrastructure/kubernetes.md) | |
| Capacity and load testing | [Capacity planning](../11-performance-and-scaling/capacity-planning.md), [measuring performance](../11-performance-and-scaling/measuring-performance.md) | [`examples/performance`](../examples/performance/README.md) |

## Recommended practices

- Write a one-page reliability summary per service: SLOs and current budget, dependencies and their fallbacks, limits, degraded modes, recovery objectives, and on-call contacts.
- Run a game day at least yearly per critical service: a dependency outage, an overload, a region or zone loss, and a restore.
- Track toil (manual, repetitive operational work) and automate the largest items.
- Review reliability work against the error budget at regular planning, not only after incidents.

## Anti-patterns

- Claiming reliability from a health endpoint, uptime of hosts, or average latency.
- SLOs copied from another service or a vendor's SLA; an internal SLO called an SLA (an SLA is a commitment with consequences).
- Paging on every cause; or paging on nothing until customers complain.
- Unbounded queues and retries; liveness probes that check dependencies.
- Recovery procedures that have never been run.

## Security considerations

Reliability controls also limit abuse: quotas, shedding, and timeouts reduce the impact of denial-of-service traffic. Degraded modes and fallbacks must keep authentication, authorization, and audit logging intact. Credential compromise is a recovery scenario with its own runbook ([secrets management](../06-security/secrets-management.md)).

## Performance considerations

Reliability and performance meet at saturation: latency rises and goodput falls once a service runs out of a resource. Capacity planning and load testing past expected peaks are required inputs to SLOs and overload limits ([performance baseline](../11-performance-and-scaling/performance-baseline.md)).

## Testing requirements

- Alert rules tested against replayed outage profiles; latency SLIs tested for bucket-boundary thresholds.
- Overload, dependency-failure, and graceful-shutdown behavior tested with the cases in the [reliability example](../examples/reliability/README.md).
- Restores and failovers exercised on a schedule, with measured recovery times compared with the objectives.

## AI agent instructions

Inspect existing SLOs, dashboards, runbooks, alert policies, limits, and probes before changing operations. Do not claim reliability from the availability of a health endpoint alone. Do not invent SLO targets, recovery objectives, or limits: propose them with evidence for an owner to approve. Follow [SLOs and alerting](slos-and-alerting.md) for alert changes and [overload and graceful degradation](overload-and-degradation.md) for limits, probes, and shutdown, and run the relevant example tests when changing them.

## Verification checklist

- [ ] SLOs with written SLIs, rationale, owner, and an agreed error budget policy.
- [ ] Burn-rate pages with runbooks; tickets for slow burns; rules in version control with tests.
- [ ] Timeouts, deadlines, and bounded retries on every network call.
- [ ] Bounded concurrency and queue time, early rejection, circuit breakers, and tested degraded modes.
- [ ] Liveness and readiness with distinct meanings; graceful shutdown within the platform's grace period.
- [ ] Recovery objectives defined and restores exercised.
- [ ] Incident process and postmortems with tracked actions.
- [ ] Operational readiness review before launch.

## References

- [Google SRE book](https://sre.google/sre-book/table-of-contents/) and [SRE Workbook](https://sre.google/workbook/table-of-contents/)
- [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) (checked 2026-12-07)
- [Amazon Builders' Library: Using load shedding to avoid overload](https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/) (checked 2026-12-07)
- [OpenTelemetry documentation](https://opentelemetry.io/docs/) and [semantic conventions for HTTP metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/) (version 1.45.0; checked 2026-12-07)

## Last reviewed

2026-12-07. Rewritten as the section's entry page, with detailed standards in [SLOs and alerting](slos-and-alerting.md) and [overload and graceful degradation](overload-and-degradation.md). Review again with those pages.
