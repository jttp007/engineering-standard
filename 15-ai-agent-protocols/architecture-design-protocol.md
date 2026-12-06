---
id: agent.architecture-design
status: draft
owner: Engineering Standards Maintainer
last_reviewed: 2026-12-06
next_review: 2027-12-06
---
# Architecture design protocol

## Objective

Require an evidence-based, right-sized design step before an AI agent implements a significant system or feature decision.

## Scope

Use this protocol for a new system, a feature crossing important module/data/security boundaries, a material topology or persistence change, or a decision with significant operational consequences. For a small change inside an established boundary, follow the implementation protocol and preserve the existing design without producing an unnecessary architecture package.

## Required 12-step workflow

1. **Understand functional requirements.** Identify users, workflows, scope, state transitions, expected behavior, abuse/failure cases, and observable acceptance criteria. Separate confirmed needs from assumptions.
2. **Identify non-functional requirements.** Capture the quality attributes that can change the design: availability, reliability/recovery, latency, throughput, capacity, security/privacy, compatibility, operability, and cost. State measurement boundary, workload, owner, and target or explicit unknown; do not invent universal numbers.
3. **Inspect existing architecture.** Read project instructions, code and tests, deployment, APIs/events, data stores, telemetry, security controls, and ADRs. Confirm actual conventions before recommending a change.
4. **Identify system boundaries.** Map actors, external systems, modules, processes, deployment units, synchronous/asynchronous flows, dependencies, and failure domains. A domain boundary does not automatically require a service or separate deployment.
5. **Identify data ownership.** Name the authoritative owner/writer, invariants, transaction and consistency boundaries, data class, tenant scope, retention/deletion, migration, backup, restore, and reconciliation needs for important data.
6. **Identify security and trust boundaries.** Trace principals, authentication, object/action/tenant authorization, secrets, network and provider trust, sensitive data, abuse cases, and audit needs. Consult the security architecture, authentication, authorization, API security, and threat-modeling standards that apply.
7. **Evaluate architectural alternatives.** Compare the existing design, the simplest viable option, and only credible alternatives against requirements. State security, data integrity, performance, compatibility, and failure trade-offs. Include a modular monolith when appropriate; microservices are never assumed to be the default.
8. **Consider operational complexity.** Account for deployment, migration, release ordering, monitoring, alerting, on-call ownership, incident response, resource limits, recovery, provider/platform dependencies, team skills, and fixed/usage costs.
9. **Consider future evolution.** Identify likely change, compatibility windows, reversible first steps, migration and retirement plan, and a measurable trigger that would justify later redesign. Do not build speculative scale or abstractions without evidence.
10. **Recommend the simplest viable solution.** Explain how the selected design satisfies actual needs, what it does not solve, which assumptions remain, and why added boundaries or technologies are worth their cost. Preserve established architecture when requirements do not justify a change.
11. **Record important decisions.** Search the ADR log. Create one ADR per significant decision before it becomes costly to reverse; use the repository template and include alternatives, advantages/disadvantages, security, operations, performance, cost, consequences, status, owner, and review trigger. Do not silently change an accepted ADR.
12. **Identify verification requirements.** Map each material requirement and risk to a test, experiment, contract check, security review, load/failure exercise, migration/restore test, telemetry signal, or owner-approved follow-up. State limitations and unverified claims.

## Justification required for new technology or boundaries

An agent MUST NOT introduce a new service, database, queue, framework, or architectural pattern without documenting:

- The concrete functional or quality requirement it addresses.
- Existing or simpler alternatives considered, including an in-process/module or current-platform option.
- Data ownership, consistency, security, and failure implications.
- Deployment, staffing/on-call, observability, migration, recovery, and lifecycle cost.
- The evidence or assumption supporting the choice, decision owner, and verification or revisit trigger.

If a requirement is unclear and materially changes data integrity, security, deployment, or user-visible behavior, ask a focused question before implementing the dependent decision. Continue independent inspection and reversible work while waiting. Do not claim a design was approved, tested, or secure when it was only proposed.

## Proportionate design output

For significant work, provide a concise design note with requirements/unknowns, current architecture, boundary/data/trust diagram, alternatives and trade-offs, recommended topology, deployment/failure/recovery approach, needed ADRs, and verification plan. Use a sequence or state diagram for timing/concurrency risks. For routine work, state only the relevant existing boundary and verification.

Consult the [system-design standard](../01-architecture/system-design.md), [architecture styles](../01-architecture/architecture-styles.md), [DDD](../01-architecture/domain-driven-design.md), [distributed systems](../01-architecture/distributed-systems.md), [API/integration architecture](../01-architecture/api-integration-architecture.md), [ADR standard](../01-architecture/architecture-decision-records.md), and [architecture review checklist](../16-checklists/architecture-review.md) as needed.

## Last reviewed

2026-12-06
