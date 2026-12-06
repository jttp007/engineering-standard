---
id: agent.planning
status: current
owner: Engineering Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Planning protocol

## Objective

Turn a request into a bounded plan that preserves user intent and exposes consequential uncertainty.

## Scope

Non-trivial feature work, architecture changes, migrations, security changes, incident remediation, and multi-step tasks.

## Procedure

1. Define outcome, users, affected workflows, and acceptance evidence.
2. Inspect existing implementation, tests, project instructions, architecture, and decision records.
3. Map dependencies, data flow, trust boundaries, consumers, and deployment constraints.
4. Identify functional and non-functional requirements: security, privacy, availability, latency, scale, compatibility, cost, and operability as relevant.
5. State confirmed facts separately from assumptions. Identify unanswered questions by impact.
6. Compare viable options using explicit criteria. Prefer a reversible, low-complexity option where adequate.
7. Break the selected approach into reviewable changes and checks, including migration, rollback, and docs if relevant.
8. Ask focused clarification for material ambiguity; proceed with conservative assumptions only when safe.

## Planning quality

A useful plan names files or components after inspection, but avoids pretending certainty about uninspected code. Do not design the entire system when the request is a local fix. Do not bury decisions in a checklist.

## AI agent instructions

Share a plan before broad edits. Update it when evidence materially changes scope. If a user asks for immediate execution on a routine task, keep planning internal and proceed within the same principles.

## Verification checklist

- [ ] Scope and observable acceptance condition are explicit
- [ ] Existing design and constraints are understood
- [ ] Risks, migrations, and rollback considered
- [ ] Assumptions and open questions categorized by impact
- [ ] Verification is proportional to the change

## References

- [Universal agent protocol](universal-agent-protocol.md)
- [Decision making](../00-foundations/decision-making.md)

## Last reviewed

2026-12-05
