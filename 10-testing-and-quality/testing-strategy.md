---
id: quality.testing-strategy
status: draft
owner: Quality Engineering
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Testing strategy

## Objective

Provide fast, trustworthy evidence that critical behavior and system boundaries work.

## Strategy

Favor a balanced test portfolio: many focused unit or component tests for deterministic rules; integration tests for databases, queues, identity, and external boundaries; a small number of end-to-end tests for critical user journeys. Add contract tests where independently deployed producers and consumers can drift. This is a heuristic, not a required numerical pyramid.

Use regression tests to preserve fixed defects, smoke tests to establish basic deployment health, and load/stress/soak tests to answer capacity or endurance questions. Security testing targets threat paths; accessibility testing combines automated checks with keyboard and assistive-technology review; visual regression tests catch unintended rendered changes. Property-based tests explore input spaces; mutation testing checks whether selected tests detect representative faults.

Choose tests by risk and behavior, not by layer alone. Include happy paths, boundaries, authorization denial, malformed input, concurrency, timeouts, duplicate delivery, migration compatibility, and recovery where relevant. Use property-based tests for broad input spaces and invariants. Use mutation testing selectively to evaluate test sensitivity.

## Test quality

Tests should be deterministic, isolated, understandable, and fast enough to run at the intended feedback stage. Prefer real behavior at integration boundaries when feasible; mock unstable external systems while preserving contract coverage. Avoid asserting private implementation details. Use generated or synthetic data and clean up owned resources.

E2E coverage is valuable for critical workflows but expensive and failure-prone; do not use it as a substitute for focused tests. Visual regression and accessibility tests complement manual interaction review. Load, stress, soak, and security testing require representative environments and explicit safety boundaries.

## Coverage and gates

Coverage is a diagnostic measure, not a quality target by itself. Gate high-risk changes on relevant behavior, not only a global percentage. Keep CI checks actionable; quarantine a flaky test with an owner, issue, and expiry rather than silently removing protection.

## Strategy by project type

- **Web product:** unit/component tests for rules and UI states, integration tests for identity and persistence, a few critical browser journeys, plus accessibility and performance checks.
- **Library or SDK:** extensive public contract and compatibility tests across supported runtime versions; test examples and migration behavior.
- **Data pipeline:** schema/contract checks, deterministic transform tests, idempotent replay, bad-record handling, and volume/backfill tests.
- **Distributed service:** focused unit tests, database/broker integration, producer-consumer contract tests, duplicate/ordering/timeout tests, and controlled load/failure exercises.
- **CLI or batch tool:** argument and exit-code tests, filesystem/network boundary tests, cancellation, interrupted work, and safe rerun behavior.

## AI agent instructions

Inspect existing test tools and patterns. Add tests that could fail on the old behavior and pass on the intended behavior. Do not claim unrun checks passed.

## References

- Google testing blog: https://testing.googleblog.com/
- OWASP Web Security Testing Guide: https://owasp.org/www-project-web-security-testing-guide/

## Last reviewed

2026-12-05
