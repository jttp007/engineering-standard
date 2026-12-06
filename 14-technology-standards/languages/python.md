---
id: technology.language.python
status: draft
owner: Python Standards Maintainer
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# Python

## Version context

Pin a supported CPython minor version for production and CI; verify the current Python support lifecycle and dependency compatibility before upgrades. As checked 2026-12-06, Python 3.15 and 3.14 were in bug-fix support, 3.13 and 3.12 in security-fix support; verify the official status table before choosing because this changes over time.

## Recommended architecture and structure

For distributable applications, use a pyproject-based package and src layout when it prevents accidental imports from the repository root. Separate domain logic from web, persistence, and command adapters. Use package boundaries that match ownership.

## Conventions and typing

Follow PEP 8 and project formatter/linter settings. Add type hints to public interfaces and complex data flow; use mypy, pyright, or equivalent consistently. Type hints do not validate runtime inputs. Prefer context managers and explicit dataclasses/models over ambiguous dictionaries.

## Implementation example

Type annotations do not reject malformed runtime values. Validate an integer-like domain invariant explicitly and reject bool, which is a subclass of int in Python.

    def parse_quantity(value: object) -> int:
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError("quantity must be a positive integer")
        return value

## Dependencies and security

Use isolated environments and a declared, reproducible lock strategy. Review licenses, maintenance, and vulnerability signals. Validate deserialized input, parameterize SQL, avoid unsafe pickle for untrusted data, and keep secrets outside source and logs.

## Testing and performance

Use pytest or the repository's established runner; isolate filesystem, clock, randomness, and network. Test supported Python versions. Profile CPU, allocations, and I/O before tuning. Choose threads, processes, or asyncio based on workload; blocking calls in an event loop need an explicit executor or async alternative.

## Deployment and anti-patterns

Build an immutable wheel or container and run as a non-root identity. Avoid import-time side effects, global mutable state, unbounded thread creation, and catch-all exceptions that return success.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Use context managers for transaction/connection lifetime. In asyncio code, propagate cancellation and deadlines, and do not block the event loop with synchronous database, filesystem, or CPU-heavy work.

## Production readiness

- [ ] Python and dependency versions are supported and reproducible
- [ ] Runtime schemas validate external data
- [ ] Tests cover boundary and concurrency behavior
- [ ] Process, logs, health checks, and shutdown are configured

## References

- Python documentation: https://docs.python.org/3/
- Python typing: https://docs.python.org/3/library/typing.html
- Python release lifecycle: https://devguide.python.org/versions/
- Python supported version status checked 2026-12-06: https://devguide.python.org/versions/

## Last reviewed

2026-12-06
