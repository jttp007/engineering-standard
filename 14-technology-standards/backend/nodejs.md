---
id: technology.backend.nodejs
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# Node.js services

## Version context

Use an actively supported LTS line for production unless a documented constraint requires otherwise; check Node.js release status when pinning or upgrading. Node.js 26.13.0 was marked LTS on 2026-10-28, with updates planned through April 2029; select the supported line that all dependencies and deployment targets can run.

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

## Backend standards mapping

Apply the shared [backend lifecycle and resource-boundary rules](../../04-backend/backend-baseline.md), [API contract rules](../../04-backend/api-design.md), [data integration rules](../../04-backend/data-integration.md), [background-work rules](../../04-backend/background-processing.md), and [observability rules](../../04-backend/observability.md). In Node.js, propagate an `AbortSignal` through outbound fetch/database/queue operations where the client supports it, set non-zero HTTP header/request timeouts for the deployment, and stop accepting work before draining active connections. Never use an unbounded promise queue as a substitute for backpressure.

## References

- Node.js docs: https://nodejs.org/docs/latest/api/
- Node.js release schedule: https://github.com/nodejs/Release
- Node.js 26.13.0 LTS release notice: https://nodejs.org/en/blog/release/v26.13.0/

## Last reviewed

2026-12-06
