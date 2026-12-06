---
id: checklist.architecture-review
status: draft
owner: Architecture Maintainer
last_reviewed: 2026-12-06
next_review: 2027-12-06
---
# Architecture review checklist

## Purpose and use

Use this checklist for a new system, significant feature boundary, material data/deployment change, or architecture review. Scale the evidence requested to the system's risk and complexity. A checked box is not proof on its own: cite the artifact, measurement, test, owner decision, or explain why a question does not apply.

Use the [system-design method](../01-architecture/system-design.md), [architecture styles](../01-architecture/architecture-styles.md), [distributed-systems standard](../01-architecture/distributed-systems.md), [API/integration architecture](../01-architecture/api-integration-architecture.md), and the [ADR standard](../01-architecture/architecture-decision-records.md) as relevant. Security review also uses the [security checklist](security-review.md) and applicable security standards.

## Severity classifications

Assign severity to the finding and its credible impact, not to a person or team. State likelihood and uncertainty in plain language; do not multiply subjective scores into false precision.

| Severity | Classification | Required disposition |
| --- | --- | --- |
| CRITICAL | A credible design path enables severe unauthorized access, unrecoverable or broad data loss/corruption, serious safety/privacy harm, or a catastrophic outage. A missing control leaves an unacceptable exposure. | Stop or redesign before implementation/release. Escalate immediately to the accountable security, data, safety, or service owner. A routine checklist exception cannot waive a critical finding. |
| HIGH | A plausible failure or control gap can cause major security exposure, integrity loss, prolonged outage, or failure of a critical quality target; ownership, recovery, or containment is materially insufficient. | Resolve before acceptance/release, or obtain explicit time-bounded risk acceptance from the authorized owner with mitigation, monitoring, and review date. |
| MEDIUM | A bounded but material gap increases operational toil, rework, partial degradation, or future change risk; a workable containment or manual recovery exists. | Assign an owner and due date or release milestone; record compensating controls and evidence for closure. |
| LOW | A non-blocking improvement would clarify the design, reduce minor complexity, or improve future maintainability without a material current risk. | Record an optional follow-up or rationale for not doing it. Do not inflate severity to force a preferred design. |

Severity is context-dependent. A missing backup can be HIGH for replaceable cache data and CRITICAL for irreplaceable records; explain the data and recovery assumptions.

## Review criteria

For each applicable row, ask for evidence and record gaps as findings. Mark not applicable only with a short reason.

| Area | Actionable review criteria and evidence |
| --- | --- |
| Requirements | Trace critical user workflows and acceptance conditions. Are functional scope, constraints, workload, quality attributes, measurement boundary, owner, and target or unresolved decision explicit? |
| Modularity and boundaries | Can reviewers identify responsibilities, interfaces, system/module/deployment boundaries, and ownership? Are domain contexts being confused with services or tiers? |
| Cohesion and coupling | Do changes that belong together stay together? Are dependencies directed and contracts explicit? Are shared schemas, tables, global state, or pass-through layers creating hidden coordination? |
| Data ownership | Name each authoritative writer and invariant. Are transactions, consistency/freshness, retention/deletion, migrations, tenant keys, backup, restore, and reconciliation explicit? |
| Security and privacy | Trace principals, trust boundaries, authentication, object/action/tenant authorization, secrets, data minimization, audit, abuse/resource limits, and threat responses. Link negative tests and residual-risk owners. |
| Scalability and capacity | State workload, peak/burst, data growth, concurrency, bottleneck hypothesis, saturation signal, and scale trigger. Do estimates include dependencies, queues, retries, indexes, and retention where relevant? |
| Performance | Budget end-to-end latency, tail percentiles, fan-out/queue time, connection pools, and expensive queries. Is the bottleneck measured or an explicit hypothesis with an experiment? |
| Reliability and recovery | Analyze partial failure, timeout, duplicate/lost work, partitions, overload, dependencies, degraded behavior, RTO/RPO, backup restore, retry/idempotency, and operator recovery. Are user-visible pending/failure states defined? |
| Observability | Can operators correlate a request/workflow across components and measure latency, errors, saturation, queue age, and business outcomes? Are alerts actionable and telemetry redacted/low-cardinality? |
| Maintainability and evolution | Are abstractions justified, interfaces stable enough, documentation discoverable, version/deprecation policy defined, and complexity proportional? Is there a reversible migration path and a trigger for redesign? |
| Testability | Map each important invariant, contract, authorization boundary, failure, and quality target to a unit/integration/contract/load/security/recovery test or exercise. State what tests cannot prove. |
| Deployment and operations | Can the team safely build, release, roll back/forward, rotate secrets, migrate data, drain work, restore, and support every deployable? Are ownership and platform quotas/limits understood? |
| Cost | Compare fixed and usage costs under the same workload, retention, availability, and recovery assumptions. Include network/egress, duplicated environments, licenses, staff/on-call, and migration. Name who owns the estimate. |
| Technical debt | Identify deliberate shortcuts, affected boundary, evidence, security/reliability/change cost, owner, mitigation, and revisit trigger. Separate evidenced debt from aesthetic preference. |
| Decisions and evidence | Are alternatives and trade-offs recorded in ADRs? Do diagrams match contracts, implementation ownership, trust boundaries, and failure paths? Are source editions and verification results traceable? |

## Finding record

Record each finding in the review or linked issue:

| ID | Severity | Scenario and impact | Evidence or gap | Required action / risk owner | Due or review date | Closure evidence |
| --- | --- | --- | --- | --- | --- | --- |
| | | | | | | |

## Review outcome

- [ ] Scope, reviewers, critical workflows, and system context are identified.
- [ ] All CRITICAL/HIGH findings have an explicit disposition before design acceptance.
- [ ] MEDIUM findings have owners, dates, and mitigation or closure criteria.
- [ ] LOW findings have a reasoned follow-up or disposition.
- [ ] ADRs, diagrams, threat model, contracts, and tracker reflect the decision.
- [ ] Verification evidence and untested assumptions are reported without overclaiming.

This checklist supports review; it is not a security certification, compliance assertion, capacity guarantee, or substitute for owner sign-off.

## Last reviewed

2026-12-06
