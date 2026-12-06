# Secure FastAPI local reference

This small FastAPI + SQLite application demonstrates a handful of controls from [The Engineering Standard](../../INDEX.md). It is synthetic-data and local-only. It is not a production service, OAuth/OIDC provider, or a complete security solution.

The checked run used Python 3.14.3, FastAPI 0.165.2, Starlette 1.10.0, Pydantic 2.14.4, `argon2-cffi` 25.1.0, pytest 9.2.0, Ruff 0.17.6, Bandit 1.9.4, and pip-audit 2.10.1 on Windows. These versions identify the verified environment, not a promise that they are the newest compatible releases.

## Architecture

- Python 3.11+, FastAPI, Pydantic request models, SQLite, `argon2-cffi`, pytest, Ruff, and Bandit.
- First-party local login verifies a password hash, then creates a short-lived opaque bearer session. The token digest is stored in SQLite; the raw token is returned once and is never persisted or logged. This endpoint does **not** implement OAuth or OIDC and must not be described as an OAuth password grant.
- A fixed demo policy maps `viewer`, `editor`, and `admin` roles to read, create, and delete operations. Every data query is scoped to the authenticated user's server-derived tenant. Unknown/cross-tenant records return the same 404.
- Pydantic models forbid extra fields and bound username, password, and record title sizes. Database operations use parameters. Validation and unexpected errors return generic bodies and request IDs; explicit structured security events omit credentials and raw request values.
- Login attempts are throttled in a bounded in-memory per-process limiter. That is a teaching control only; it is not distributed, durable, proxy-aware, or suitable for production abuse protection.
- The process uses no application signing secret: session tokens are random per login and stored as digests. Seed passwords are read interactively, hashed using Argon2id (19 MiB, two passes, parallelism one), and never accepted as a command-line argument. The database path is configurable with `ENGINEERING_STANDARD_DB`; protect the resulting file with the local OS account. Do not place real secrets or data in the demo.
- The server binds to `127.0.0.1` when run below, disables interactive API docs, has no CORS policy because no browser client is included, and does not set HSTS because this local example uses HTTP. These settings are not a production TLS/proxy profile.

The full [worked threat model](THREAT_MODEL.md) records boundaries, assets, entry points, STRIDE threats, controls, verification, and residual risks.

## Run locally

From this directory, create an isolated environment and install the locked dependencies:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.lock
.\.venv\Scripts\python -m pip install --no-build-isolation --no-deps -e .
```

If using another supported Python version, replace `py -3.14` with that interpreter. Do not install the project into a global Python environment.

`requirements.lock` pins package versions observed in the verified Python 3.14.3 environment; it does not contain artifact hashes. Regenerate it from a clean environment when dependencies change, run tests and the audit again, then review the diff. The project version ranges alone are not the lock.

Create synthetic credentials interactively; this seeds a local SQLite file and does not print or store the raw password:

```powershell
.\.venv\Scripts\python -m secure_fastapi_demo.seed --tenant "Synthetic North" --username "editor.north" --role editor
```

Start the server on loopback only:

```powershell
.\.venv\Scripts\python -m uvicorn secure_fastapi_demo.app:app --host 127.0.0.1 --port 8000
```

The sample database defaults to `secure-demo.sqlite3` beside the application package. Set `ENGINEERING_STANDARD_DB` to an absolute local path to change it. The example ignores its local SQLite artifacts.

## Verification

Run all selected local gates from PowerShell:

```powershell
.\scripts\check.ps1
```

The gates are also available separately:

```powershell
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\ruff.exe check src tests
.\.venv\Scripts\bandit.exe -q -r src
.\.venv\Scripts\pip-audit.exe -r requirements.lock
```

The tests use a temporary SQLite database with synthetic users across two tenants. They cover missing/invalid authentication, session hashing/expiry/revocation, viewer/editor/admin enforcement, cross-tenant object isolation, strict input rejection, SQL metacharacters, safe response headers/errors/logs, and local login throttling. They do not probe any external or production system.

`pip-audit` checks pinned package versions against public advisory data; that metadata lookup is not a test against an application endpoint. Run it when network access to the advisory service is permitted, and retain the database/check date with its result.

## Limitations and production next steps

Do not bind to a LAN or public interface. Before any hosted use, replace this first-party demo login with an established OIDC provider and a reviewed Authorization Code + PKCE client profile; add MFA/passkey and account-recovery workflows; configure TLS at a reviewed edge; use a production data store and migration/backup plan; add durable distributed throttling, centralized protected audit logging, provider-specific IAM and secrets controls, production resource limits and observability; and create a deployment-specific threat model. Conduct authorized DAST only against an isolated environment that the owner has approved. Local unit tests and scans cannot establish production security.
