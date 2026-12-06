---
id: architecture.adr
status: draft
owner: Architecture Maintainer
last_reviewed: 2026-12-06
next_review: 2027-12-06
---
# Architecture decision records

## Objective

Keep a concise, durable record of why a system-shaping choice was made, which alternatives were considered, and what evidence or changed conditions would justify revisiting it.

## When an ADR is mandatory

Create one ADR for each distinct decision that is architecturally significant: it materially changes system structure, a quality attribute, dependency, interface, data ownership or consistency boundary, or construction/deployment method. The following decisions require an ADR:

- Create, merge, or move a system, service, module, bounded context, or external trust boundary.
- Select or replace a primary datastore, persistence model, consistency guarantee, or cross-owner workflow.
- Introduce or materially change a public API, event/message contract, identity mechanism, or tenant isolation model.
- Select a major framework/platform, deployment topology, or dependency that is costly to reverse or expands operational responsibility.
- Accept a security, privacy, reliability, recovery, performance, or material cost trade-off that affects more than a local implementation.
- Make a decision that commits multiple teams, customers, or long-lived data to a compatibility or migration path.

The accountable architecture owner MAY define a local materiality threshold (for example, affected data class, users, teams, service boundary, recurring cost, or recovery obligation) and SHOULD document it. Avoid inventing a universal dollar, traffic, or team-size threshold. A routine internal refactor, naming choice, or reversible implementation detail within an accepted boundary does not need an ADR; capture it in code/design notes when useful.

**Timing:** the decision owner MUST record the choice before implementation crosses the point where changing it is materially more costly, risky, or disruptive. If an incident requires immediate action before a complete ADR is practical, record the temporary decision and owner in the incident/change record, then create or update the ADR during follow-up before treating the emergency path as a permanent design.

## Required content

Use the [ADR template](../17-templates/architecture-decision-record.md). Every record MUST identify:

- Stable ID and concise title; decision owner; date; status; review trigger; and related/superseding ADRs.
- Context and problem, including users or workflows affected, measurable requirements, relevant assumptions, evidence, and consequences of no change.
- Constraints and decision drivers, including legal/contractual obligations, existing architecture, security and data classification, deployment/team limits, cost, and required quality attributes.
- Viable alternatives, including keeping the current design or the simplest option. State why each was accepted or rejected and include disadvantages as well as advantages.
- One clear decision and its rationale tied to the drivers; identify any conditions or unresolved assumptions.
- Advantages and disadvantages of the selected option.
- Security, privacy, operational, performance, and cost implications. State a reasoned “not applicable” where a dimension truly does not apply.
- Consequences and follow-up: migrations, compatibility, rollout/rollback, monitoring, ownership, verification, accepted risks, and triggers to revisit.

Link evidence rather than copying long specifications. For source-based decisions, record source name, edition/version, URL, and check date. For benchmarks, record workload, environment, tool/version, and limitations. Never describe an assumption, estimate, or proposed target as observed fact.

## Status and lifecycle

Use exactly one status:

| Status | Meaning |
| --- | --- |
| proposed | Alternatives or approval are still under review; implementation must not make the decision irreversible. |
| accepted | The accountable decision owner accepted the choice, trade-offs, and follow-up. |
| rejected | The option or proposal was considered and declined; retain the rationale if it may recur. |
| superseded | A later ADR changes or replaces this decision; link the replacement and retain this record. |

Search the decision log before creating a record. An accepted ADR is immutable in meaning: correct factual errors with a traceable edit or addendum, and use a new ADR when the decision changes. Preserve historical records; do not silently erase a decision because implementation drifted. Keep status synchronized with the real decision and link all related records.

ADRs document one decision each. They do not replace a system design, detailed API/data contract, threat model, risk exception, runbook, or test plan. Link those artifacts. A risk exception still needs its own authorized owner and expiry/review date under the relevant policy.

## Decision-quality examples

| Weak decision | Decision that can be reviewed and acted on |
| --- | --- |
| “Use microservices because they scale better.” No workload, ownership boundary, consistency requirement, cost model, or verification is named. | “Keep scheduling and slot-capacity invariants in one modular application and relational transaction while one team owns the workflow. Do not split inventory now because the workflow needs an immediate capacity invariant and no evidence requires independent deployment. Accept shared-release and database-contention costs. Revisit if team ownership, isolation obligations, or measured database saturation changes.” This states an assumption, alternative, trade-off, and review trigger; validate the actual workload before adopting it. |

The first statement is not repaired by adding a diagram or tool name. The second is useful only if the stated workflow and ownership match the project and the consequences have an owner.

## AI agent instructions

Inspect existing ADRs before proposing a decision. Use the [architecture design protocol](../15-ai-agent-protocols/architecture-design-protocol.md) for significant work. Do not silently change an accepted decision; prepare a proposed superseding record and make the affected code, data migration, security, operations, and rollback consequences explicit.

## References

- [Architectural Decision Records community](https://adr.github.io/)
- [Michael Nygard: Documenting Architecture Decisions](https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions.html)

The ADR community describes an ADR as capturing one architecturally significant choice, its rationale, trade-offs, and consequences. This repository adds security, operations, performance, cost, and verification fields to suit its review requirements.

## Last reviewed

2026-12-06
