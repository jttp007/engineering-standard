---
id: development.coding
status: draft
owner: Development Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Production coding standard

## Objective

Keep code correct, explicit, maintainable, and safe to change.

## Scope

All implementation languages; language-specific guides may refine syntax and tooling.

## Requirements

- Follow the repository's formatter, linter, naming, and file organization. Do not add a competing style system.
- Name variables, functions, modules, and types by domain intent and make units or timezones explicit where ambiguity can cause errors.
- Keep functions cohesive and bound side effects at clear edges. Use abstractions when they remove real duplication or isolate change.
- Make invalid states hard to represent where practical. Validate external data at system boundaries and preserve type information.
- Handle every error deliberately: propagate when the caller can act, translate at boundaries, and preserve causal context without exposing internal details to users.
- Use structured logs with stable event names and correlation identifiers; protect secrets and personal data, bound cardinality, and avoid logging the same failure at every layer.
- Manage resources with language idioms that guarantee cleanup, cancellation, and bounded lifetime.
- Use concurrency primitives appropriate to the language; define synchronization, ownership, cancellation, and backpressure. Bound threads, tasks, goroutines, queues, file handles, and memory.
- Avoid mutable shared state and hidden global configuration.
- Maintain backward compatibility for public or persisted contracts unless an approved migration plans otherwise.
- Justify dependencies by capability, provenance, maintenance, license, and security posture; remove unused dependencies.

## Recommended practices

Prefer readable control flow, small interfaces, cohesive modules, immutable values where useful, explicit dependency injection at integration boundaries, and comments that explain why. Refactor in behavior-preserving steps with focused tests.

## Anti-patterns

Magic values, broad exception swallowing, ambiguous booleans, undocumented side effects, excessive inheritance, speculative generic frameworks, copy-pasted business rules, unchecked casts, unbounded resource creation, and dead code kept “for later.”

## Verification

Use automated formatting, linting, type checking, and tests already established by the repository. For public APIs, check compatibility and documentation. For performance-sensitive code, measure representative workloads before tuning.

## AI agent instructions

Discover local conventions before changing them. Keep diffs focused. Do not reformat unrelated files or introduce a dependency merely to avoid a small, clear implementation.

## References

- [Type safety](type-safety.md)
- [Error handling](error-handling.md)
- [Refactoring](refactoring.md)

## Last reviewed

2026-12-05
