---
id: technology.backend.fastapi
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# FastAPI

## Version context

Pin FastAPI, Starlette, Pydantic, Python, and ASGI server versions as compatible dependencies. Review breaking changes and Python support before upgrades.

## Architecture and structure

Use routers by feature/domain, dependencies for explicit request-scoped concerns, and services for business orchestration. Keep Pydantic request/response schemas separate from persistence models when contracts differ.

## Conventions and dependencies

Use type hints and Pydantic for runtime boundary validation. Make sync versus async behavior explicit; blocking calls must not run on the event loop. Keep dependency scopes and lifespan-managed resources clear. Lock the Python environment.

## Security and testing

Enforce application authorization for the function, object, properties, and tenant; generated OpenAPI docs and OAuth scopes are not sufficient object authorization. Use strict request models for security-sensitive writes, configure CORS explicitly, protect secrets, bound payloads, and parameterize SQL. Test ASGI routes, validation failures, negative authorization, safe error responses, auth/session revocation, lifespan, and dependency outages.

Use the [authentication standard](../../06-security/authentication.md) for OAuth/OIDC selection. FastAPI tutorials that demonstrate an OAuth2 password-flow form show framework mechanics; they do not make that grant appropriate for a deployed system. RFC 9700 prohibits the Resource Owner Password Credentials grant. For a local teaching example that is not an OAuth endpoint, see the [secure FastAPI reference](../../examples/secure-fastapi/README.md).

## Performance and deployment

Use an ASGI server with bounded worker and connection counts; scale from measured CPU, memory, and I/O. Set timeouts, readiness, graceful shutdown, and proxy headers narrowly. Avoid multiple workers each exceeding DB pool capacity.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Use lifespan for process-owned clients/pools and deterministic cleanup. Keep `async def` endpoints on non-blocking dependencies; ordinary `def` handlers are run through the framework's thread pool, whose capacity must be considered. Use dependencies for identity/resource wiring, but enforce object and tenant policy in the operation that owns the invariant.

## Anti-patterns and production readiness

Avoid blocking async endpoints, leaking internal exception detail, conflating ORM and public schemas, and treating docs generation as validation. Verify dependencies, authorization, pool math, OpenAPI contract, and production worker lifecycle.

## References

- FastAPI documentation: https://fastapi.tiangolo.com/
- Pydantic documentation: https://docs.pydantic.dev/latest/
- FastAPI lifespan and async behavior: https://fastapi.tiangolo.com/advanced/events/ and https://fastapi.tiangolo.com/async/ (reviewed 2026-12-06)

## Last reviewed

2026-12-06
