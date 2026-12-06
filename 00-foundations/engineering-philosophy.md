---
id: foundations.philosophy
status: current
owner: Engineering Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Engineering philosophy

## Objective

Set the shared reasoning model for engineering decisions made by people and coding agents.

## Scope

Applies across the lifecycle and technology stack. Domain standards add detail where the risk or technology requires it.

## Operating model

Understand the problem and constraints before choosing a design. Preserve useful existing architecture. Prefer the smallest change that satisfies verified requirements and leaves the system understandable. Make consequential trade-offs explicit. Design for safe failure, recoverability, and observable behavior. Secure data and boundaries by default. Test the behavior and failure conditions that matter.

Quality is not one metric. Correctness, security, reliability, usability, maintainability, delivery speed, and cost can conflict. State the relevant constraint, expected impact, and acceptance evidence rather than claiming an abstract optimum.

## Decision sequence

1. Establish desired behavior, users, data, trust boundaries, and measurable constraints.
2. Inspect the working system, architecture, dependencies, deployment path, and recorded decisions.
3. Identify failure, abuse, migration, rollback, and operational cases.
4. Compare the simplest viable approaches and the cost to change each later.
5. Select an approach, record assumptions and reversibility, then verify against acceptance criteria.

## Practices

- Use proven patterns when they address a concrete constraint; do not adopt a pattern because it is fashionable.
- Prefer modular monoliths and simple deployment topology until independent scaling, ownership, fault isolation, or release cadence justifies distribution.
- Treat external input, dependencies, identities, configuration, and deployment artifacts as security-relevant.
- Make behavior visible through useful logs, metrics, traces, and user-facing errors without leaking secrets or personal data.
- Optimize based on representative measurements and explicit budgets.
- Favor reversible changes; use staged rollout and compatible data migrations for high-impact deployments.

## AI agent instructions

State what evidence informed the design. Separate repository facts from assumptions. Ask before deciding unresolved requirements that materially affect security, data integrity, or business behavior. Keep the proposal proportional to the request and report any trade-off.

## References

See [authoritative sources](../18-reference/authoritative-sources.md).

## Last reviewed

2026-12-05
