# Python web framework examples

Executable evidence for the [FastAPI](../../14-technology-standards/backend/fastapi.md) and [Django](../../14-technology-standards/backend/django.md) guides. Each framework gets a small application that applies the guide's rules, and tests that show each rule working, plus a few tests that show the framework's default or a common mistake doing the wrong thing. Nothing here needs a network, a database server, or a running web server: FastAPI runs in process through its test client, and Django uses an in-memory SQLite test database.

The broader [secure FastAPI reference](../secure-fastapi/README.md) covers tenant-scoped REST, idempotency, jobs, tracing, and webhooks; this example covers the framework-specific settings and behaviours that the guides name.

## What it contains

| File | What it does |
| --- | --- |
| `fastapi_app/app.py` | `create_app(settings)` builds a FastAPI 0.165 application: a lifespan that opens and closes a process-wide pool; an app-wide `max_body_size` (FastAPI leaves bodies unlimited unless one is set) and a smaller per-route limit; `TrustedHostMiddleware` and an explicit CORS allowlist without credentials; documentation and the OpenAPI schema turned off in production; a bearer-token dependency and an admin router guarded by a router-level dependency; tenant-scoped object lookups that answer 404 for other tenants' objects; strict Pydantic request models (`extra="forbid"`, `strict=True`) and response models that leave internal fields out; RFC 9457 problem details for HTTP, validation, and unexpected errors, without echoing input; a deadline on an upstream call with `anyio.fail_after`; a `Depends(..., max_concurrency=2)` limit on an expensive dependency; a `yield` dependency whose cleanup runs on errors; and three demonstration routes that sleep in an `async` route, in a sync route, and with `await`. |
| `django_app/` | A Django 6.1 application: notes owned by users, a `ModelForm` with an explicit field allowlist, views that scope every query to the signed-in user, a bounded list that loads owners with `select_related` and uses Django 6.1's `fetch_mode(FETCH_RAISE)` so any lazy load raises, a side effect registered with `transaction.on_commit`, an async view that uses `request.auser()` and the async ORM, Django 6.0's built-in Content Security Policy with per-response nonces, bounded request parsing, and `settings_production.py`, which reads the secret from the environment, turns on HTTPS-only settings, and silences one deployment check by ID with a reason. |
| `manage.py` | Runs Django commands, for example `python manage.py check --deploy --settings=django_app.settings_production`. |

## What the tests check

| Test file | Checks |
| --- | --- |
| `test_fastapi_app.py` (33) | The lifespan opens and closes the pool; the `yield` dependency closes its session after success and after a 404; requests before startup get 503; missing, unknown, non-bearer, and empty credentials get 401 problem details; another tenant's project looks exactly like a missing one; the admin router needs the admin role; every operation in the OpenAPI schema outside the public list answers 401 without credentials; the tenant comes from the identity and internal fields are not returned; unknown fields, strings, floats, and booleans for integers, and out-of-range values are rejected; validation errors do not echo the submitted value, while FastAPI's default 422 body does; an unexpected error returns a generic 500 without its message; the app-wide limit rejects a 70 KB body on a route without its own limit, the route limit rejects a 3 KB body, and a streamed body without `Content-Length` is counted; a slow upstream gets a 504 within the deadline; unknown hosts get 400; only the listed origin passes CORS, without credentials; documentation and schema are off in production; two requests to an `async` route that calls `time.sleep` take twice as long as one, while a sync route and an `await` run them concurrently; six concurrent requests never run the limited dependency more than twice at once. |
| `test_django_app.py` (30) | Owners see their notes and other users get the same 404 as for a missing note; anonymous users are sent to log in; lists show only the caller's notes; a POST without a CSRF token is rejected; posted `owner` and `featured` fields are ignored; invalid forms report field names; the notification runs after commit and not at all after a rollback; the list runs three queries for 3 or 30 notes; page sizes are bounded and must be ASCII digits; lazy loading in a loop runs one query per row and `FETCH_RAISE` turns it into an error; templates escape user content; responses carry a CSP with a fresh nonce that matches the page's script, `nosniff`, `DENY` framing, and a referrer policy; unknown hosts, oversized bodies, and too many fields get 400; the async view counts with the async ORM and refuses anonymous users; a synchronous query inside async code raises `SynchronousOnlyOperation`; the test settings fail the deployment checks (HSTS, SSL redirect, secure cookies, weak secret, `DEBUG`), while the production settings pass them with only `security.W021` silenced, and refuse to load without a secret. |

## Run it

Python 3.12 or newer.

```bash
cd examples/python-web
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.lock
pytest && ruff format --check . && ruff check . && mypy
DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(60))')" \
  python manage.py check --deploy --settings=django_app.settings_production --fail-level WARNING
```

## Recorded result

On 2026-12-07 in a Linux container: 63 passed on Python 3.14.6 (five consecutive runs with warnings treated as errors) and on Python 3.12.3, and again in a fresh Python 3.12 environment installed from `requirements.lock`. Ruff and mypy in strict mode (with the django-stubs plugin) are clean. `manage.py check --deploy` with the production settings reported "no issues (1 silenced)". Versions: FastAPI 0.165.2, Starlette 1.10.0, Pydantic 2.14.4, Django 6.1.4, httpx2 2.18.1, pytest 9.2.0, pytest-django 4.14.0, Ruff 0.17.6, mypy 2.4.1, django-stubs 6.1.3.

Fifty-three mutations each failed at least one test: in FastAPI, no app or route body limit, unknown fields or lax coercion allowed, negative budgets, a bypassed tenant check, 403 revealing existence, no admin check, any authorization scheme, the tenant taken from elsewhere, default validation errors, exception text in a 500, no upstream deadline, any host, any origin, credentials allowed cross-origin, the schema on in production, the pool never closed, sessions not closed on errors, internal fields returned, no concurrency limit, requests served before startup, and the two concurrency demonstrations reversed; in Django, unscoped detail and list queries, no `select_related`, unbounded or zero page sizes, non-ASCII digits, the owner not set, the side effect before commit, a synchronous query in the async view, the async view without authentication, the detail view without `login_required`, the form accepting `owner` and `featured`, no CSRF or CSP middleware, `unsafe-inline` scripts, no `object-src`, framing allowed, default body and field limits, any host, a leaky referrer policy, a missing secret accepted, no HTTPS redirect, no HSTS, cookies sent over HTTP, an extra silenced check, empty production hosts, and user content marked `|safe`. A first-round mutation that turned documentation on in production was dropped: FastAPI serves the documentation pages only when the schema URL is set, so with the schema off it changed nothing.

## Limits

- The FastAPI test client and `httpx2.ASGITransport` run the application in process. Server behaviour (Uvicorn or another ASGI server's worker count, timeouts, proxy headers, and graceful shutdown) is not exercised.
- Authentication uses fixed bearer tokens to keep the example small; the [authentication standard](../../06-security/authentication.md) covers OpenID Connect and session design.
- The Django example uses SQLite and the default user model; PostgreSQL connection pooling, migrations under load, the admin site, the new `django.tasks` framework, and Django REST framework are not exercised.
- The timing tests rely on 0.3-second sleeps and generous thresholds; they passed repeatedly here, but a heavily loaded machine could make them slower.
