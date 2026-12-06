---
id: development.type-safety
status: draft
owner: Development Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-12-05
---
# Type safety

## Objective

Use the type system to make contracts and invalid states visible to developers and tools.

## Requirements

Model domain distinctions explicitly: identifiers, units, money, time instants versus local dates, nullable and optional values, and success versus error outcomes. Validate untrusted data at runtime even in statically typed languages; types do not validate JSON, database rows, environment variables, or network input by themselves.

Prefer exhaustive handling for closed variants and enums. Contain unsafe casts, reflection, dynamic values, and foreign-function boundaries. Define conversion and serialization rules explicitly. Avoid types so generic or nested that ordinary operations become difficult to understand.

## Language-aware guidance

Use compiler-enforced nullability and strict modes where a project can adopt them incrementally. In dynamically typed ecosystems, use schemas or validators at boundaries and annotations with static analysis where practical. For SQL, preserve null semantics and constraints in the schema. Do not confuse static types with authorization or validation.

## AI agent instructions

Trace data from deserialization to use. Identify where invariants are checked and test malformed and absent values. Avoid weakening strictness globally to resolve a local issue.

## Verification checklist

- [ ] External input is runtime-validated
- [ ] Nullability, units, and time semantics are explicit
- [ ] Unsafe casts and dynamic boundaries are narrow
- [ ] Invariants are tested at the responsible boundary

## References

- TypeScript handbook: https://www.typescriptlang.org/docs/handbook/intro.html
- Python typing: https://docs.python.org/3/library/typing.html
- Rust book: https://doc.rust-lang.org/book/

## Last reviewed

2026-12-05
