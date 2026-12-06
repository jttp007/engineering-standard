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

## Secure coding requirements

- Treat network, file, environment, database, message, and user input as untrusted. Parse once with a strict schema, allowlist expected fields and values, bound size/depth/count, and validate domain invariants at the server boundary. Static types do not validate runtime data.
- Preserve data as data. Use parameterized SQL and safe ORM/query APIs; avoid shell interpolation, dynamic evaluation, unsafe deserialization, and string-built LDAP/NoSQL/HTML queries. If a language boundary requires interpolation, use its context-specific encoder or structured API. Validate output for its final sink: HTML text, attribute, URL, JavaScript, CSS, SQL, and shell contexts are different.
- Keep security checks close to the operation they protect. Enforce authentication, object/property/function authorization, tenant isolation, and business invariants server-side on every path, including background jobs, exports, alternate HTTP methods, and bulk operations.
- Handle exceptions at trust boundaries with stable user-safe errors and correlation IDs. Do not return stack traces, raw exception text, SQL details, filesystem paths, credentials, or full invalid inputs. Preserve useful diagnostic context in access-controlled logs with explicit redaction and log-injection-safe encoding.
- For network fetches from user-influenced URLs, apply the SSRF policy in [API security](../06-security/api-security.md): scheme and destination constraints, DNS rebinding-safe address validation, redirect revalidation, time/size limits, and egress controls. Do not assume a URL parser alone is a security check.
- For uploads, treat filename, extension, MIME type, and contents as untrusted. Enforce size/count limits, inspect expected signatures, generate storage names, store outside executable/public paths with restrictive permissions, and handle archive expansion limits. Use quarantine/malware analysis when the threat and content lifecycle warrant it.
- Protect business invariants under retries and concurrency with transactions, unique constraints, idempotency, version checks, and explicit authorization. Test abuse cases such as coupon/invitation reuse, resource exhaustion, races, replay, and quantity/ownership manipulation.
- Use secure platform defaults and narrow capabilities. Apply browser protections (CSP, `nosniff`, framing controls, secure cookies, CSRF controls) only where the application serves or is consumed by browsers; document proxy/TLS termination assumptions. Do not add HSTS to a local HTTP-only example or a host before HTTPS rollout is correct.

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
- [OWASP Top 10:2025](https://top10.owasp.org/2025/) (awareness taxonomy, not a complete coding standard).
- [OWASP Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html), [XSS Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html), and [Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Injection_Prevention_Cheat_Sheet.html) Cheat Sheets; reviewed 2026-12-05.
- [OWASP File Upload](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) and [SSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) Cheat Sheets; applicability depends on whether the code accepts files or fetches destinations.
- [Security baseline](../06-security/security-baseline.md) and [API security](../06-security/api-security.md).

## Last reviewed

2026-12-05
