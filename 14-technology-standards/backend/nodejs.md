---
id: technology.backend.nodejs
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Node.js services

## Version context

Use an actively supported LTS line for production unless a documented constraint requires otherwise; check Node.js release status when pinning or upgrading.

## Architecture and structure

Use ES modules or CommonJS consistently per package. Organize source by domain and keep transport, persistence, and external services at boundaries. Put multiple executables under explicit entry points.

## Conventions and dependencies

Declare engine range and package manager; commit lockfile. Use async/await consistently and propagate AbortSignal or equivalent cancellation. Centralize configuration validation and avoid import-time side effects.

## Security and testing

Use maintained auth and crypto libraries, safe HTTP defaults, schema validation, parameterized database calls, and dependency/secret scanning. Test logic, DB contracts, and HTTP journeys; include async rejection and timeout cases.

## Performance and deployment

Avoid blocking the event loop; move CPU-heavy work to worker threads/processes or a separate service when measured. Bound request bodies, sockets, pools, and queues. Deploy immutable non-root images, with readiness/liveness, signal handling, and graceful shutdown.

## Anti-patterns and production readiness

Avoid unhandled promises, unbounded listeners, sync filesystem/network calls in request paths, floating production dependencies, and returning internal stack traces. Verify supported Node, lockfile, timeouts, resource bounds, health, and shutdown.

## References

- Node.js docs: https://nodejs.org/docs/latest/api/
- Node.js release schedule: https://github.com/nodejs/Release

## Last reviewed

2026-12-05
