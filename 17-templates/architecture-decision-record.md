---
id: template.adr
status: draft
owner: Architecture Maintainer
last_reviewed: 2026-12-06
next_review: 2027-12-06
---
# Architecture decision record template

## Metadata

- ID and title:
- Decision owner:
- Decision date:
- Status: proposed / accepted / rejected / superseded
- Review trigger and next review date:
- Related ADRs:
- Supersedes / superseded by:
- Implementation state:

## Context

Describe the system and current situation. Link relevant code, diagrams, telemetry, contracts, policies, and earlier decisions. Separate verified evidence from assumptions.

## Problem

State the architectural question, user or system impact, desired outcome, and consequence of making no change.

## Constraints and decision drivers

List binding constraints separately from preferences. Include quality-attribute scenarios and measurable targets/owners where known; state unknowns and who will resolve them.

## Alternatives considered

Include at least the current design or simplest viable option and every credible alternative. Explain why an option is viable or rejected. Record evidence and significant unknowns.

| Alternative | Advantages | Disadvantages and risks | Fit to constraints and evidence |
| --- | --- | --- | --- |
| Current / simplest option | | | |
| Alternative 2 | | | |

## Decision

State one decision in a direct sentence. Explain how it addresses the problem and decision drivers, and identify conditions that would invalidate the choice.

## Advantages

List the benefits expected from the selected option and how they will be observed.

## Disadvantages

List accepted costs, limitations, failure exposure, and opportunity cost. Do not hide these under “future work.”

## Security implications

Describe affected assets, identities, trust and tenant boundaries, authorization, privacy, secrets, audit, threat assumptions, mitigations, and residual risk. Link a threat model or approved risk exception where needed.

## Operational implications

Describe deploy/release ownership, on-call and support skills, monitoring/alerting, dependency failure behavior, backup/restore, recovery, capacity limits, and rollback or forward-fix plan.

## Performance implications

State expected latency, throughput, data-volume, concurrency, and scaling effects with workload assumptions and evidence. Identify what must be measured or load-tested; avoid unsupported capacity claims.

## Cost implications

Compare fixed and usage-based resources, licensing, data transfer/retention, migration, staffing, and operational support over the relevant horizon. Name assumptions and owner.

## Consequences

Record positive, negative, and neutral effects; migration/backfill and compatibility steps; follow-up actions with owner and due/review date; verification evidence; and revisit triggers. Link implementation work and operational documentation.

## Status

The current status is the value in Metadata. Record who changed it, when, and why. For superseded decisions, link the replacing ADR and preserve this record.
