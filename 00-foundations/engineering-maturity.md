---
id: foundations.maturity
status: current
owner: Engineering Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Engineering maturity

## Objective

Help teams choose controls proportionate to service risk and operational capacity.

## Maturity is contextual

There is no universal maturity score or target stage. Evaluate a service against its impact, threat exposure, data sensitivity, change rate, recovery needs, and team capacity. A small service can require strong controls if it handles sensitive data or safety-critical behavior.

## Capability progression

1. **Visible:** ownership, users, dependencies, data classification, and deployment path are known.
2. **Repeatable:** changes are reviewed; builds and checks are reproducible; backups and recovery are exercised.
3. **Measured:** service objectives, security risks, performance budgets, and operational signals have owners.
4. **Adaptive:** incidents and measured outcomes drive corrective action; architecture evolves through reviewed decisions.

These are capabilities, not a certification or numerical rating.

## Assessment method

For each capability, record the evidence, gaps, impact, owner, and next practical action. Prioritize unsafe gaps by plausible impact and exposure. Reassess after material architecture changes, incidents, or changed obligations.

## Anti-patterns

- Equating tool count or process weight with quality.
- Publishing an unvalidated score without defined evidence.
- Treating a checklist as proof that a control works in production.
- Applying high-cost controls without understanding risk or ownership.

## AI agent instructions

Describe evidence and gaps; do not invent maturity scores, compliance claims, or organization-wide capabilities from repository text alone.

## Last reviewed

2026-12-05
