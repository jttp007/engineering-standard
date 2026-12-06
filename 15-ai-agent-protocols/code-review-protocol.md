---
id: agent.code-review
status: current
owner: Engineering Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Code review protocol

## Objective

Find material correctness, security, reliability, compatibility, and maintainability defects before accepting a change.

## Review method

1. Read the change description, acceptance criteria, diff, and relevant surrounding code.
2. Trace changed behavior through inputs, state, dependencies, callers, and failure paths.
3. Check authorization, validation, sensitive data, injection, concurrency, idempotency, and resource bounds as applicable.
4. Inspect migrations, API/event contracts, feature flags, configuration, rollout, and rollback.
5. Check that tests cover changed behavior and meaningful negative cases; verify claims against actual output.
6. Review docs, logs, metrics, alerts, and operational recovery.
7. Report findings by impact and location with a concrete failure scenario and actionable correction. Separate findings from questions and style preferences.

## Finding quality

A finding should explain the trigger, impact, and why the current evidence is insufficient. Do not report speculative issues as facts. Do not approve a change solely because checks pass.

## AI agent instructions

Prioritize defects over praise or stylistic commentary. Avoid repeated findings for one root cause. State if the review is limited by missing context or unexecuted checks. Never invent line numbers or test results.

## References

- [Code review checklist](../16-checklists/code-review.md)
- [Definition of done](../00-foundations/definition-of-done.md)

## Last reviewed

2026-12-05
