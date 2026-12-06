# Worked threat model: local secure FastAPI reference

**Model status:** local implementation checks completed 2026-12-06; independent security review pending.

**Owner:** Engineering Standards Maintainer

**Security reviewer:** Security Engineering (independent review pending)

**Reviewed:** 2026-12-06

**Scope:** synthetic-data, developer-local FastAPI and SQLite reference, with a one-shot worker function exercised by tests. The API binds to loopback only. It is not a production deployment, identity provider, distributed queue, multi-instance service, or internet-exposed API.

## Purpose and assumptions

Demonstrate a small authenticated API with password verification, revocable opaque bearer sessions, role and tenant checks, strict request models, parameterized SQLite access, idempotent create behavior, tenant-scoped background jobs, structured request correlation, and a sample signed-webhook receiver with durable duplicate suppression. The app makes no outbound network calls and handles no uploaded files or real personal data.

Assumptions: the operator controls the local OS account and code; the process and DB file are not shared with untrusted local users; Python dependencies are installed from the declared lock; the developer starts the server on `127.0.0.1`; sample credentials are synthetic and only used in tests. Localhost is not a trust boundary against other processes running as the same user, malware, browser-origin attacks, or a misconfigured reverse proxy.

## System boundary and components

- **C1 — Seed operator:** runs a local CLI and supplies synthetic usernames/passwords and tenant/role assignments; the CLI hashes the password and inserts only the hash.
- **C2 — API client:** local test client or developer-owned client. It sends JSON and a bearer token; it is not a trusted source for tenant, role, owner, or database identifiers.
- **C3 — FastAPI process:** parses/validates request models, checks opaque token digest, expiry and revocation, resolves current user/role/tenant, enforces permissions, applies business rules, and emits redacted structured events. It accepts one explicitly sample-specific signed webhook format.
- **C4 — SQLite file:** stores synthetic tenants/users, Argon2id hashes, record rows, token digests, idempotency results, queued/completed jobs, and webhook event identifiers/payloads. It is protected by the local user's filesystem permissions.
- **C5 — Python runtime/dependencies:** FastAPI, Pydantic, Argon2 implementation, SQLite library, and ASGI test client. Dependencies are outside first-party code but run inside the process boundary.
- **C6 — Local worker invocation:** calls the job processing function against the same SQLite file; it is not a separate hardened process or broker consumer.
- **C7 — Synthetic webhook sender:** a test client with the shared demo HMAC secret; no real provider or remote sender is integrated.

**Excluded:** cloud/IAM, remote identity provider, OAuth/OIDC implementation, MFA, account recovery, production secrets manager, distributed rate limiting, TLS certificate termination, reverse proxy, containers, external services, production data, and external/production security testing.

## Assets and security properties

| Asset | Confidentiality / integrity / availability need | Owner and impact |
| --- | --- | --- |
| User password input and Argon2id hash | Password stays transient; hash protected from offline guessing; login availability bounded | Security Engineering; hash theft can enable offline cracking |
| Opaque bearer token and stored digest | Token is secret; only digest is persisted; expiry and revocation are enforced | Application owner; token theft enables access until expiry/revoke |
| Tenant membership and roles | Integrity of tenant/user/role relationship; current server-side source | Application owner; tampering can cross tenant or elevate privilege |
| Synthetic records | Tenant confidentiality, record integrity, bounded availability | Demo owner; cross-tenant access invalidates the demonstration |
| Security and request logs | Useful attribution/correlation without credential, raw body, or tenant leakage | Demo owner; leakage harms privacy; local logs are not tamper-evident |
| Idempotency keys/results, job payloads/results, webhook delivery IDs and payloads | Prevent duplicate effects, preserve tenant boundaries, limit retained data | Demo owner; duplication, cross-tenant disclosure, or unbounded retention harms users |
| Source, dependency lock, and configuration | Integrity and reproducibility; no embedded credentials | Repository maintainer; tampering can alter all controls |

## Actors and entry points

| Actor | Capabilities / trust |
| --- | --- |
| Anonymous local caller | Can submit login and API requests to loopback; controls all body, path, header, and record identifiers |
| Authenticated viewer | Can read only records in the authenticated tenant |
| Authenticated editor | Can read/create records in the authenticated tenant; cannot grant roles or administer users |
| Authenticated tenant admin | Can perform explicitly permitted admin operations only inside their tenant |
| Authenticated editor/admin | Can submit a synthetic job within the authenticated tenant; cannot choose job tenant or inspect another tenant's job |
| Webhook sender | Knows the demo shared secret and can sign only sample events; its headers and body remain untrusted until signature, freshness, size, type, and schema checks pass |
| Local worker operator | Invokes the one-shot worker against the local database and can process queued jobs; local OS access is trusted by the demo |
| Local OS user/operator | Can start/stop process, read/change local DB and source; this identity is trusted by the local demo and is out of scope for in-app isolation |
| Dependency maintainer/attacker | Dependency update or compromised package may execute in process; reviewed dependency pins and monitoring reduce but do not eliminate supply-chain risk |

Entry points: `POST /auth/login`, `POST /auth/logout`, protected record list/detail/create/delete operations, `POST /jobs`, `GET /jobs/{id}`, `POST /webhooks/demo`, W3C trace-context and idempotency headers, raw webhook body parsing, SQLite open/read/write, worker invocation, seed CLI, runtime environment configuration, and dependency installation. Record deletion is the only admin-only API operation; role assignment is seed-operator-only.

## Data flow and trust boundaries

```mermaid
flowchart LR
  O[Seed operator] -->|synthetic account data| S[Seed CLI]
  S -->|Argon2id hash, tenant, role| DB[(Local SQLite file)]
  C[Local API client] -->|JSON credentials / bearer token, loopback HTTP| API[FastAPI validation and policy]
  API -->|password verify; token digest; tenant-scoped SQL| DB
  C -->|tenant-scoped job request| API
  API -->|durable queued job plus trace ID| DB
  W[Local one-shot worker] -->|claim and complete one queued job| DB
  H[Synthetic webhook sender] -->|timestamp, event ID, HMAC and bounded raw JSON| API
  API -->|verify, validate, deduplicate and store event| DB
  API -->|redacted event| L[Local process log]
  W -->|job outcome and trace correlation| L
  API -->|JSON response, no internal errors| C
```

- **TB1 — client to API:** untrusted serialized HTTP input and bearer token cross into the process. Loopback HTTP protects against neither same-user malware nor malicious local processes; never bind the demo publicly.
- **TB2 — API to SQLite:** trusted code constructs parameterized queries, but request-derived identifiers remain untrusted. Tenant scope is derived from the verified user record and included in the query.
- **TB3 — operator/seed to persisted account data:** local operator can choose role and tenant; only trusted local seed activity may grant admin. No API request may set its own role or tenant membership.
- **TB4 — application to dependency/runtime:** Python packages execute with process privileges. The lock and scanner evidence lower supply-chain uncertainty but do not establish provenance by themselves.
- **TB5 — authenticated client to job store/worker:** client controls the job title and trace-context header, but server-derived tenant and user are stored. The worker consumes persisted data; it has no broker authentication, lease, retry, or separate service identity.
- **TB6 — webhook sender to receiver:** the sender controls every header and byte. The receiver verifies a timestamp/event-ID/body HMAC using one local shared secret, enforces a five-minute freshness window and 16 KiB read limit, validates one schema, and durably records a unique event ID before returning success. This sample has no key rotation, provider identity, secret manager, or business-effect handler.

## Threat analysis (STRIDE and business abuse)

| ID / category | Actor, path, asset and harm | Controls and owner | Verification / residual risk |
| --- | --- | --- | --- |
| T1 Spoofing | Anonymous caller guesses or steals a password through login; account/session compromise | Argon2id password hashes, generic auth failure, opaque random bearer token, short expiry; Security Engineering | Wrong password and unknown user produce same response; log check contains no secret. No MFA, identity proofing, or recovery in this local sample. |
| T2 Spoofing / replay | Caller replays a stolen bearer token; protected data exposed until invalidated | Store only SHA-256 token digest, compare by digest lookup, expiry, logout revocation, no token in logs; App owner | Test successful use then logout and rejected replay; same-user local malware can still steal in-memory/client token before revocation. |
| T3 Tampering / elevation | Caller supplies `tenant_id`, `role`, or protected fields in body to change ownership/access | Strict Pydantic schema forbids extra fields; identity context loaded server-side; admin-only delete policy; App owner | Test extra `tenant_id`/`role` rejected. Role assignment is only available to the trusted local seed operator. Compromise of local OS/operator remains in scope assumption. |
| T4 Information disclosure | User substitutes another tenant's record ID to read or delete its data | Every data query includes authenticated tenant; absent cross-tenant object returns uniform 404; Data owner | Cross-tenant list/detail/delete tests. A future update, cache/search/export path must preserve tenant key and is not implemented. |
| T5 Tampering / business abuse | Editor or viewer attempts a forbidden create/delete/admin action or mass assignment | Separate viewer/editor/admin decisions; default deny; response schema excludes internal tenant fields; App owner | Role matrix negative tests. No complex transactional business flow exists; concurrency invariants need additional tests if added. |
| T6 Repudiation | A user denies a login or privileged change; insufficient evidence or logs contain credentials | Emit structured security event with generated correlation ID and action/outcome; omit password, token, and raw body; App owner | Capture log events and assert secret strings are absent. Logs are local and not tamper-evident or centrally retained. |
| T7 Denial of service | Caller sends malformed/large input or repeatedly invokes Argon2 login to consume CPU/memory | Pydantic field length bounds; bounded per-process login throttle; bounded streaming webhook body; Argon2 minimum cost; no external exposure; App owner | Invalid-input, webhook-size, and throttle tests. General API routes have no global body cap, distributed rate limiting, connection limit, or load test; reverse proxy/gateway required before any network deployment. |
| T8 Injection | Caller places SQL-like strings in identifiers or record fields and changes query behavior | SQL parameters; typed/length-bounded values; no dynamic SQL; Data owner | Test SQL metacharacter values remain literal data and do not bypass tenant scope. |
| T9 Exceptional condition | Database or handler error leaks stack, filesystem, query, or credentials | Generic error response with request ID; app log records event/correlation only and omits exception details; App owner | Force a controlled internal error and assert response contains no exception detail. Process logs are local and not centrally protected. |
| T10 Supply-chain tampering | Malicious or vulnerable dependency changes code execution or exposes tokens | Exact-version lock, local Bandit, public-advisory dependency audit, and code review; Maintainer | On 2026-12-06, pip-audit 2.10.1 reported no known vulnerabilities in the lock after setuptools was updated to a fixed release. This snapshot can age; locking alone does not establish trusted publisher/build provenance. |
| T11 Misconfiguration | Developer binds to `0.0.0.0`, enables unsafe debug, publishes DB, or adds permissive CORS | Run command binds `127.0.0.1`; no debug mode; local-only warning; no CORS needed; Maintainer | A local Uvicorn smoke request returned 401 with request ID and `Cache-Control: no-store`; tests verify response headers. Runtime can be misconfigured manually; no production deployment profile is supplied. |
| T12 Tampering / duplicate effect | Client retries a create after an uncertain response, or reuses a key with changed content; duplicate records or hidden conflicting intent | Required key bound to user, tenant, and operation; canonical request hash; effect and stored response share a transaction; expired entries are replaced; App owner | Tests assert same-key replay returns the original response once and changed payload returns 409. Retention is only 24 hours and cleanup is opportunistic when that same key is reused; production needs a documented retention policy and durable transactional semantics. |
| T13 Information disclosure / authorization bypass | A caller guesses a job ID from another tenant or submits a job with forged tenant data | Job tenant comes from authenticated principal; status query always filters by that tenant; strict input schema; App owner | Tests assert viewer submission is denied and another tenant receives 404. The local worker is trusted and does not demonstrate separate worker IAM or tenant-specific side effects. |
| T14 Spoofing / replay / resource exhaustion | Attacker forges or replays a webhook, substitutes event metadata, reuses an event ID with different signed content, sends oversized input, or floods receiver | HMAC-SHA256 binds timestamp, event ID, and exact raw bytes; freshness window, constant-time comparison, content-type/schema checks, streaming body cap, unique durable delivery key; App owner | Positive, identical-duplicate, event-ID/content conflict, changed-body, changed-ID, bad-signature, stale-time, invalid-schema, and oversized-body tests. Shared secret is sample-only; no provider-specific verification, rotation, per-sender quota, global ingress controls, or retention cleanup. |
| T15 Repudiation / log leakage | Job or webhook processing cannot be correlated, or user-controlled values/secrets leak into logs | JSON request-completion and event logs include generated request/trace/span IDs and bounded route/outcome fields; job carries trace ID; webhook logs omit raw payload and event ID; App owner | Tests check request/trace propagation and credential redaction; worker logs completion. There is no OpenTelemetry SDK/exporter, durable audit store, tenant attribution in job logs, or tamper-resistant central retention. |

## Verification evidence — 2026-12-06

- `scripts/check.ps1`: 30 pytest cases passed; Ruff format/lint, Bandit, `pip-audit`, and `pip check` passed. Tests cover positive and negative REST/auth/tenant checks, OpenAPI equality, transactional idempotency, job workflow and isolation, trace correlation/redaction, and webhook signature/freshness/duplicate/event-ID conflict handling. Ruff's B008 check is narrowly ignored in `pyproject.toml` because FastAPI dependency injection uses `Depends()` defaults.
- `pip-audit -r requirements.lock`: no known vulnerabilities on the checked date. The first audit found affected setuptools 81.0.0; the build/dev requirement and lock were updated to setuptools 84.2.1 before the passing run. Advisory data can change.
- Started Uvicorn bound to `127.0.0.1` and probed only `http://127.0.0.1`; unauthenticated `/records` returned 401 with a request ID and `no-store`. No external application or production system was tested.
- Independent application-security review remains pending; these results do not make the sample or the standard validated.

## Residual risks and explicit non-goals

This app is an educational local sample. It does not demonstrate production OAuth/OIDC, MFA/passkeys, account recovery, TLS termination, federated/workload IAM, high-availability/session-store behavior, a distributed broker/worker lease/retry/dead-letter workflow, robust distributed rate limiting, real OpenTelemetry instrumentation, central tamper-resistant audit logging, bounded production data retention/secure deletion, cloud/provider key management, container hardening, disaster recovery, or legal/privacy approval. SQLite and same-user local isolation are not a production multi-tenant boundary. The webhook is a single-secret demonstration with a sample-only signature scheme and no provider identity or rotation. Do not expose this server to a LAN or internet. Any transition to hosted use requires a new threat model and production design review.

No residual risk is accepted by this model. Any production risk acceptance must be explicit, time-bounded, and approved by the accountable human owner.

## Change and review triggers

Revisit this model if the app adds a browser UI, external identity provider, cookie auth, uploads, outbound URL fetch, another webhook provider/event/effect, new role, tenant-management endpoint, non-synthetic data, brokered jobs or schedules, containers, deployment beyond loopback, or a new persistence/cache layer. On completion, record exact test/tool commands and observed results in the security review and tracker; scanner success is not proof that threats are absent.

## References

- [Threat modeling standard](../../06-security/threat-modeling.md) and [API security standard](../../06-security/api-security.md).
- [Authorization standard](../../06-security/authorization.md), [authentication standard](../../06-security/authentication.md), and [security testing standard](../../06-security/security-testing.md).
- [OWASP Top 10:2025](https://top10.owasp.org/2025/); [OWASP API Security Top 10:2023](https://api-security.owasp.org/editions/2023/en/0x11-t10/).
- [NIST SP 800-218 v1.1 Final](https://csrc.nist.gov/pubs/sp/800/218/final), February 2022; [RFC 9700 / BCP 240](https://www.rfc-editor.org/rfc/rfc9700.html), January 2025.
