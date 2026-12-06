---
id: foundations.decision-making
status: current
owner: Engineering Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Engineering decision making

## Objective

Make decisions proportionate, evidence-based, explicit, and revisable.

## Decision classes

- **Routine and reversible:** follow existing patterns; record the choice in code or review summary.
- **Material but local:** compare viable options and record the rationale in the technical specification or pull request.
- **Cross-cutting or costly to reverse:** write an ADR before implementation or before the decision becomes difficult to change.
- **Safety, legal, privacy, or security critical:** involve the accountable human owner and applicable specialist; do not infer acceptance from silence.

## Decision method

1. State the problem, desired outcomes, and non-negotiable constraints.
2. Identify current system behavior, dependencies, consumers, and recorded decisions.
3. Define decision criteria such as security, correctness, operability, compatibility, latency, cost, and team capability.
4. Compare at least the viable baseline and one alternative for consequential choices. Avoid inventing options that do not meet constraints.
5. State uncertainties, failure modes, reversibility, and evidence still needed.
6. Select, document, implement, and revisit when a named trigger occurs.

## Requirements hierarchy

Follow README.md. If two constraints at the same level conflict, ask the accountable owner or identify a safe interim behavior. Do not assume a convenient interpretation when the outcome changes business behavior or data integrity.

## Decision quality

A good decision record captures context, chosen option, alternatives, consequences, ownership, and review triggers. It does not claim that the chosen option is universally best.

## AI agent instructions

For non-trivial tasks, summarize decision criteria and assumptions. Do not introduce a new architecture without understanding the existing system. Seek clarification for material unresolved ambiguity; otherwise use a conservative, documented assumption.

## References

See [ADR template](../17-templates/architecture-decision-record.md).

## Last reviewed

2026-12-05
