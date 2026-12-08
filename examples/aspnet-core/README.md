# ASP.NET Core example

Executable evidence for the [ASP.NET Core](../../14-technology-standards/backend/aspnet-core.md) guide. A small Minimal API (tenant-scoped projects with an exchange-rate lookup) runs on Kestrel with the framework only: no NuGet package in the application, and xUnit v3 in the tests. The tests start the real application on loopback ports, use raw TCP connections where `HttpClient` would hide what Kestrel does, and run the built application as a child process to stop it with `SIGTERM`. A few tests show a framework default or a common mistake doing the wrong thing. Nothing needs a network or a database: the "upstream" exchange-rate service is a local Kestrel server started by the tests.

## What it contains

| File | What it does |
| --- | --- |
| `src/Projects/ProjectsApp.cs` | `Build(args, configure)` builds the application without starting it. It binds `Kestrel:Limits` explicitly (Kestrel itself reads only endpoints and certificates from its section), turns the `Server` header off, sets the minimum body data rate, the host's shutdown timeout, and a readiness delay during which `/readyz` answers 503 before the server stops listening. Options are validated at startup; the authorization fallback policy requires a token on every endpoint and every unmatched path unless it says `AllowAnonymous`. Middleware order: request IDs and security headers outermost (both set their headers when the response starts, because the exception handler clears the headers of the response it replaces), then the exception handler, status-code pages, routing, authentication, authorization, and the access log. |
| `src/Projects/CreateProject.cs` | The create body: exactly `application/json` with no `Content-Encoding`; `JsonDocument` with duplicate names refused and a depth of 32 (400 for malformed JSON); unknown members listed by name; `JsonSerializerOptions.Strict` with case-sensitive names and numbers only from numbers (422 with JSON Pointers); then DataAnnotations after trimming. The budget query takes exactly one known currency and nothing else. |
| `src/Projects/RatesClient.cs` | A typed `HttpClient` on its own `SocketsHttpHandler`: no redirects, no decompression, bounded connections. One deadline (a linked `CancellationTokenSource`) covers headers and body and is linked to `HttpContext.RequestAborted`, so a deadline and a client that went away are told apart; only a 200 is an answer; the body is read up to 16 KiB plus one byte; the rate's type and range are checked. |
| `src/Projects/TokenAuthentication.cs` | An `AuthenticationHandler` for `Authorization: Bearer`: tokens are looked up by SHA-256 digest; challenges are problem details with `WWW-Authenticate: Bearer realm="api"`. |
| `src/Projects/ServiceOptions.cs` | `IValidateOptions` for the `Service` section: an https URL (http only for loopback) with no credentials, query, or fragment; 1 to 1000 token digests; bounded timeout and body limit. Messages name the setting, never the value. |
| `src/Projects/Problems.cs`, `Store.cs` | RFC 9457 problem details with fixed titles, a request ID, and at most 20 field errors; a tenant-scoped, capacity-limited store with UUIDv7 IDs that stands in for a database. |
| `src/Projects/appsettings.json` | Production limits (16 KiB headers, 10 s header timeout, 65 s keep-alive, 240 B/s minimum body rate after 5 s), a 10 s shutdown timeout with a 5 s readiness delay, a 2 s upstream deadline, a 16 KiB body limit, and JSON console logs with scopes. |

## What the tests check

148 test cases in 78 test methods.

| Test file | Checks |
| --- | --- |
| `ContractTests.cs` (23) | The production limits from `appsettings.json` reach Kestrel; probes are public; a walk over the endpoint data source checks that everything outside the public list answers 401, and so do unmatched paths; 401 is a problem with a `Bearer` challenge for missing, wrong, Basic, short, trailing-text, and lower-case `bearer` credentials; create returns 201, a `Location`, and only public fields; unknown members, wrong JSON types, `[]`, `null`, and out-of-range values are 422 with pointers; errors never echo the input; malformed JSON, duplicates (including an escaped duplicate), and an empty body are 400; declared and chunked bodies over the limit are 413, anonymous clients are refused first, and a declared length over the limit is refused before the body arrives; other media types (`text/plain`, `json-seq`, `merge-patch+json`, `vnd+json`) and gzip are 415; identical 404s for another tenant, a missing ID, and a malformed one; 404 and 405 (with `Allow`) are problems; security headers on successes and errors and no `Server` header; the request-ID rule; the strict query, and another tenant's project is a 404 before its query is checked; conversion; a 504 after the deadline with the upstream call cancelled; 502s logged as warnings and not quoted; a client that disconnects cancels the upstream call in under 250 ms with nothing logged as a warning; readiness turns 503 during the delay while liveness stays 200; the access log records the route. |
| `ServerLimitsTests.cs` (6) | With 1-second timeouts: limits reach Kestrel; a connection that sends nothing is closed with no bytes; a slowloris client is cut off by the total header timeout with Kestrel's own 408 (no security headers); oversized headers get 431; an idle keep-alive connection is closed; a body slower than the minimum rate ends with a 408 problem that has the security headers. |
| `ShutdownTests.cs` (2) | `StopAsync` lets an in-flight request finish with `Connection: close`, refuses new connections, and the store is disposed only with the host; a shutdown timeout of 500 ms cancels the request's token so the upstream sees the cancellation and the client never gets a 200. |
| `ProcessTests.cs` (2) | The built `Projects.dll` as a child process: `SIGTERM` finishes the in-flight request, the JSON log shows the access line after "Application is shutting down", and the exit code is 0; invalid configuration (a URL with a password, a raw token) stops startup with a non-zero exit code, names `Service:RatesUrl` and `Service:ApiTokens`, and prints neither secret. |
| `DefaultsTests.cs` (5) | The anti-patterns: `JsonSerializerOptions.Web` matches names without regard to case, reads numbers from strings, ignores unknown members, and keeps the last duplicate, and Minimal API body binding uses it and accepts `application/merge-patch+json`; `Kestrel:Limits` in configuration is ignored by a plain application, which also sends `Server: Kestrel`; the Development environment shows an exception's message to a browser, and the example in Development still does not; `new HttpClient()` waits 100 seconds and follows redirects. |
| `FailureTests.cs` (1) | An unexpected exception (the store has been disposed) is a bare 500 problem with the request ID, the security headers, and no exception text; the error log entry carries the exception and the request ID, and the access log records 500 rather than the 200 the response held when the exception passed. |
| `RatesClientTests.cs` (12) | The path and `Accept` header; only three upper-case letters are sent; only a 200 is an answer; answers outside the contract; the largest rate; a size cap exact to the byte and an endless body stopped at the cap; a gzip answer is not inflated and no `Accept-Encoding` is sent; one deadline covers headers and body even when the caller would wait longer; the caller's cancellation passes through as cancellation, not as a timeout; an unreachable upstream fails fast as an error, not a timeout; redirects are not followed. |
| `UnitTests.cs` (24) | JSON Pointer escaping and the error cap; tenant scoping, UUIDv7 IDs, the public view, capacity, and a closed store; token digests; every configuration rule with messages that never contain the value; parsing boundaries, required and blank fields, wrong types, unknown and escaped names, malformed JSON, and nesting; the budget query; conversion in decimal with half-up rounding (`100 × 1.005` is 101, where `Math.Round` on a double gives 100). |

## Run it

The .NET 10 SDK (any 10.0 feature band; `global.json` rolls forward).

```bash
cd examples/aspnet-core
dotnet build Projects.slnx -warnaserror
dotnet test --solution Projects.slnx
dotnet list Projects.slnx package --vulnerable --include-transitive
```

The suite takes about 15 seconds; the limit and shutdown tests wait on real timeouts.

## Recorded result

On 2026-12-08 in a Linux container with .NET SDK 10.0.115 (runtime 10.0.15), all 148 test cases passed, and passed three more times pinned to two CPUs (`taskset -c 0,1`), the size of a CI runner. Of eleven later full runs, one reported a single failing test whose name was not captured; the other ten, seven of them on two CPUs and three of those alongside the Laravel suite, passed.

Ninety deliberate bugs were each run against the tests. The first run of 89 caught 81; it led to three fixes in the application (the access log recorded 200 for a request that ended in an exception, the `X-Request-Id` header disappeared from 500 responses, and the exception handler logged outside the request-ID scope) and to stronger tests: an exact error cap, a readiness check that actually observes the 503 (which needed the readiness delay), and another tenant's project with a bad query. Three mutations were rewritten so they compiled, one that removed unreachable code was dropped with the code, and two were added for the delay. In the final run 88 of 90 were caught. The two that survive change nothing observable: removing `ValidateOnStart` (endpoint mapping reads the validated options while the application is built, so startup still fails) and removing the line that clears `ProblemDetails.Detail` (nothing in the application sets a detail; the line is kept as defence in depth). The bugs covered tenant scoping, IDs, capacity, the closed store, pointer escaping, every configuration rule and message, the token digest and bearer format, the challenge, the outbound client's redirect, decompression, currency, status, size, deadline, cancellation, and range rules, duplicates, depth, unknown and case-varied names, number handling, trimming, length and range limits, error order, the query rules, each Kestrel limit and its binding, the `Server` header, the shutdown timeout and readiness delay, problem-detail customisation, the fallback policy, request IDs, middleware order, security headers, the access log, readiness, liveness, the endpoint size limit, media types and encodings, 413 and 408 answers, `Location`, the public view, request-abort propagation, 502 and 504, rounding, and each production setting.

## Limits

- Only HTTP/1.1 over plain TCP on loopback is exercised. TLS, HTTP/2 and HTTP/3, a reverse proxy, forwarded headers, and a load balancer's timeouts are not.
- The store stands in for EF Core and a connection pool; no migrations, transactions, or pool limits are exercised.
- Tokens are fixed digests to keep the example small; the [authentication standard](../../06-security/authentication.md) covers OpenID Connect, JWT validation, and cookies (where antiforgery applies).
- There is no rate limiter; `Microsoft.AspNetCore.RateLimiting` partitioned by tenant is the usual choice, and the Laravel example shows per-tenant limiting.
- CI runs the suite on .NET 10 only. .NET 11 (STS) was not run here.
- The timing tests use deadlines of 300 ms to 1.5 s with generous upper bounds; they passed repeatedly on two CPUs, but a heavily loaded machine could make them slower.
