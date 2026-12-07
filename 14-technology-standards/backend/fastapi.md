---
id: technology.backend.fastapi
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# FastAPI

## Version context

Checked 2026-12-07:

- **FastAPI 0.165.2** (5 December 2026) is current; it still uses 0.x versions, and minor releases can break behaviour, so pin the exact version and read the release notes before each upgrade. It runs on **Starlette 1.10.0** and **Pydantic 2.14.4**.
- **Python 3.11 or newer.** FastAPI 0.162.6 (13 November 2026) dropped Python 3.10.
- **Request limits are new and off by default.** FastAPI 0.164.0 added `max_body_size` for the app, routers, and routes; the documentation says "If you don't set a limit anywhere, FastAPI leaves the body size unlimited". Over the limit it returns 413 and counts bytes even without `Content-Length`. FastAPI 0.165.0 added `form_limits` (defaults 1,000 fields, 1,000 files, and 1 MiB per text field; over the limit returns 400).
- **Dependency concurrency limits.** FastAPI 0.163.0 added `Depends(..., max_concurrency=n)`; waiting does not use a worker thread, and each `Depends` object, event loop, and process has its own limit. Releases 0.162.5 and 0.162.7 fixed `yield` dependency cleanup when a request is cancelled, so older versions can leak resources on disconnects.
- **Recent breaking changes.** 0.160.0 applies a parameter model's `extra` setting to every field in the same location (with `extra="forbid"`, fields declared elsewhere are rejected); 0.162.0 stopped inferring `False` for omitted boolean form fields.
- **Starlette advisories in 2026.** CVE-2026-48710 ("BadHost", CVSS 6.5, fixed in Starlette 1.0.1, published 28 May 2026): a malformed `Host` header could make `request.url.path` differ from the routed path, so middleware that authorizes by `request.url` could be bypassed. CVE-2026-48817 (fixed in 1.1.0): `HTTPEndpoint` dispatched any HTTP method name to a matching attribute. CVE-2026-48818 (fixed in 1.1.0): `StaticFiles` on Windows could open an outbound SMB connection for a UNC path. Rebuild images and virtual environments that vendor Starlette; checking the host is not enough.
- **Test client.** Starlette 1.10 warns that using `httpx` with its test client is deprecated and asks for `httpx2`, a fork of httpx 0.28.1 with the same public API, published under Pydantic.
- The tested example is [`examples/python-web`](../../examples/python-web/README.md) (FastAPI 0.165.2, Python 3.12 and 3.14). The broader [secure FastAPI reference](../../examples/secure-fastapi/README.md) covers tenant-scoped REST, idempotency, jobs, tracing, and webhooks.

## Recommended architecture and structure

- Build the application in a factory (`create_app(settings)`) so tests can create it with test settings and no import-time side effects.
- Group routes in `APIRouter`s by feature; put cross-cutting requirements such as authentication on the router (`dependencies=[Depends(require_admin)]`) so a new route inherits them.
- Keep business rules in plain functions or services that take typed arguments; route functions translate HTTP to calls and back.
- Keep Pydantic request and response models separate from persistence models whenever the public contract and the storage differ, which is almost always.
- Open process-wide resources (database pools, HTTP clients) in the `lifespan` context manager and close them in its `finally`; use `yield` dependencies for request-scoped resources.

## Conventions and dependencies

- Use `Annotated[..., Depends(...)]` aliases for shared dependencies; reuse the same alias where a shared `max_concurrency` limit is intended.
- Choose `async def` only when every call inside is non-blocking. A blocking call (`time.sleep`, a synchronous database driver, `requests`) inside `async def` stops every request on that event loop; use `def` (FastAPI runs it in the thread pool) or the library's async API.
- Do not use `from __future__ import annotations` in modules that define routes or models inside functions: FastAPI reads annotations at runtime and cannot resolve local names, so a body model silently becomes a query parameter.
- Pin FastAPI, Starlette, Pydantic, the ASGI server, and every transitive dependency in a lock file; upgrade deliberately and run the full test suite.

## Security requirements

- **Limit request size.** Set `max_body_size` on the application (and smaller limits on routes that need them) and review `form_limits` for routes that accept forms or files. Without them, a client can send an unlimited body.
- **Authenticate by dependency, deny by default.** Attach authentication to routers, keep an explicit list of public routes, and test that every other operation in the OpenAPI schema answers 401 without credentials. Do not authorize in middleware by matching `request.url.path`; use route dependencies, or `scope["path"]` if middleware is unavoidable (CVE-2026-48710).
- **Authorize objects in the operation.** Look objects up scoped by tenant or owner, and answer 404 for another tenant's object exactly as for a missing one. OpenAPI security schemes and OAuth scopes are not object authorization.
- **Strict input models.** Use `model_config = ConfigDict(extra="forbid", strict=True)` for request bodies that change state, so unknown fields (mass assignment) and coerced values (`"12"`, `true`, `1.0` for an integer) are rejected. Take identity and tenant from the authenticated user, never from the body.
- **Response models.** Declare `response_model` (or a return type that is a public model) so internal fields never leave the service.
- **Errors.** Register handlers that return RFC 9457 problem details for `HTTPException`, `RequestValidationError`, and `Exception`. FastAPI's default 422 body repeats each submitted value under `input`; replace it so secrets and personal data are not echoed. Follow [error handling](../../02-development/error-handling.md).
- **Hosts, origins, and documentation.** Use `TrustedHostMiddleware` with the real host names, an explicit CORS origin list (no `*` with credentials), and set `openapi_url=None` and `docs_url=None` in production unless the documentation is intended to be public.
- **Authentication flows.** Use the [authentication standard](../../06-security/authentication.md) for OAuth and OpenID Connect. FastAPI's tutorials use the OAuth2 password form to show framework mechanics; RFC 9700 prohibits the Resource Owner Password Credentials grant for real systems.
- **Static files.** Upgrade Starlette to 1.1.0 or newer before serving `StaticFiles` on Windows (CVE-2026-48818), and keep uploaded files out of static directories.

## Testing strategy

- Use `TestClient` as a context manager so the lifespan runs; install `httpx2` for it. Use `httpx2.AsyncClient` with `ASGITransport` for concurrency tests.
- Test each route's authentication, tenant scoping, validation failures (including unknown and coerced fields), error bodies (no echoed input, no exception text), body limits, and timeouts of upstream calls.
- Add a structural test that every non-public operation requires credentials, so new routes are checked automatically.
- Test that `yield` dependencies clean up after errors, and that lifespan resources close.
- For performance-sensitive routes, add a concurrency test that would fail if a blocking call were added to an `async def` route.

## Performance considerations

- Size the thread pool and database pool together: each sync route call holds a thread, and each worker process has its own pools. Workers × pool size must stay under the database's connection limit.
- Put deadlines on every upstream call (`anyio.fail_after` or the client's timeout) and limit expensive dependencies with `max_concurrency` so overload queues instead of piling up.
- Measure before switching between `def` and `async def`; the right choice depends on the libraries used, not on speed claims.

## Deployment standards

- Run under an ASGI server (Uvicorn, Hypercorn, or Granian) with a bounded number of workers chosen from measured CPU and memory, request and keep-alive timeouts, and graceful shutdown so the lifespan's cleanup runs.
- Trust forwarded headers only from the known proxy (Uvicorn's `--forwarded-allow-ips`), and validate `Host` at the proxy as well as in the application.
- Expose separate liveness and readiness endpoints; report not ready until the lifespan has opened its resources.
- Rebuild images when Starlette or FastAPI publish security fixes.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Use the lifespan for process-owned clients and pools, dependencies for identity and request-scoped resources, and enforce object and tenant policy in the operation that owns the invariant. Run long work as [background jobs](../../04-backend/background-processing.md), not `BackgroundTasks`, when it must survive a restart.

## Common anti-patterns

- No `max_body_size`, relying on a proxy that is not configured or not present in every environment.
- Blocking calls inside `async def` routes.
- Authorization in middleware by path prefix, or only in OpenAPI security metadata.
- Returning ORM objects or dataclasses without a response model; internal fields leak.
- Lax request models that accept unknown fields or coerce types for state-changing operations.
- The default validation error body in production, echoing submitted secrets.
- `from __future__ import annotations` with locally defined models, turning bodies into query parameters.
- Interactive documentation and the schema exposed on production APIs by accident.
- `BackgroundTasks` for work that must not be lost.

## Production readiness checklist

- [ ] FastAPI, Starlette (1.1.0 or newer), Pydantic, and the ASGI server pinned; Python 3.11 or newer.
- [ ] `max_body_size` set on the application, with route limits and `form_limits` where needed.
- [ ] Authentication on routers; every non-public operation tested for 401; no path-based authorization in middleware.
- [ ] Object lookups scoped by tenant or owner, 404 for others' objects.
- [ ] Strict request models; response models on every route; problem-details handlers without echoed input.
- [ ] Trusted hosts, explicit CORS origins, and documentation off unless intended.
- [ ] Deadlines on upstream calls; `max_concurrency` on expensive dependencies; pools sized for workers.
- [ ] Lifespan opens and closes resources; readiness waits for it; graceful shutdown configured.

## Implementation examples

The tested [Python web example](../../examples/python-web/README.md) shows each rule. Limits, hosts, origins, and documentation are set where the application is created:

```python
app = FastAPI(
    lifespan=lifespan,
    max_body_size=settings.max_body_bytes,  # unlimited unless set
    docs_url=None if production else "/docs",
    openapi_url=None if production else "/openapi.json",
)
app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins),
                   allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"],
                   allow_credentials=False)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(settings.allowed_hosts))
```

A strict model, a smaller route limit, the tenant from the identity, and a response model that drops internal fields:

```python
class ProjectIn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str = Field(min_length=1, max_length=100)
    budget_cents: int = Field(ge=0, le=1_000_000_000)

@app.post("/projects", status_code=201, response_model=ProjectOut, max_body_size=2048)
def create_project(body: ProjectIn, user: CurrentUser, _db: Session) -> Project:
    ...
```

A test shows the difference the validation handler makes: FastAPI's default 422 response to `{"amount": "card 4111 1111 1111 1111"}` contains the card number, and the example's handler returns only the field location and message. Another test sends two requests at once: to an `async def` route that calls `time.sleep(0.3)` they take at least 0.55 seconds, while the same sleep in a `def` route or as `await anyio.sleep(0.3)` finishes both in under 0.5 seconds. Fifty-three deliberate bugs across this example and the Django one each made a test fail.

## References

- [FastAPI release notes](https://fastapi.tiangolo.com/release-notes/) (0.160.0 to 0.165.2; checked 2026-12-07)
- [FastAPI: Request body limits](https://fastapi.tiangolo.com/advanced/request-body-limits/) (checked 2026-12-07)
- [FastAPI: Lifespan events](https://fastapi.tiangolo.com/advanced/events/) and [concurrency and async](https://fastapi.tiangolo.com/async/) (reviewed 2026-12-06)
- [CVE-2026-48710 (Starlette "BadHost")](https://ccb.belgium.be/advisories/warning-vulnerability-starlette-framework-and-related-frameworks-fastapi-exposes), [CVE-2026-48817](https://advisories.gitlab.com/pypi/starlette/CVE-2026-48817/), and [CVE-2026-48818](https://security-tracker.debian.org/tracker/CVE-2026-48818) (checked 2026-12-07)
- [httpx2 migration guide](https://pydantic.dev/docs/httpx2/get-started/migration/) (checked 2026-12-07)
- [Pydantic documentation](https://docs.pydantic.dev/latest/)
- [Python web examples](../../examples/python-web/README.md) and [secure FastAPI reference](../../examples/secure-fastapi/README.md)

## Last reviewed

2026-12-07. Versions and advisories checked on that date; the example ran on Python 3.14.6 and 3.12.3. Review again at each FastAPI or Starlette minor release, and when a Starlette advisory is published.
