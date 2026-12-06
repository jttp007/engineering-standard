---
id: architecture.adr
status: draft
owner: Architecture Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Architecture decision records

## Objective

Preserve the context and consequences of decisions that are costly to reverse.

## When to write an ADR

Write one for a new system boundary, storage or consistency model, identity mechanism, public contract, major dependency, deployment topology, security control, or decision with substantial cross-team impact. Do not write an ADR for routine local implementation details.

## Requirements

An ADR has a stable identifier, concise title, date, status, decision owner, context, constraints, considered options, decision, positive and negative consequences, security and operational impact, migration or rollback, and review triggers. Status is proposed, accepted, superseded, or rejected. Preserve superseded records and link the replacement.

Decide before implementation becomes difficult to reverse. If implementation changes the outcome, update the ADR. An ADR records a decision; it does not replace a design spec, threat model, or operational runbook.

## AI agent instructions

Search existing decisions before proposing a new one. Do not silently edit an accepted decision; propose an amendment or superseding ADR. Use the [ADR template](../17-templates/architecture-decision-record.md).

## References

- ADR community: https://adr.github.io/

## Last reviewed

2026-12-05
