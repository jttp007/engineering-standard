# Go service example

Executable evidence for the [Go services](../../14-technology-standards/backend/go-services.md) guide. A small API (tenant-scoped projects with an exchange-rate lookup) is built with the standard library only: `net/http` and its `ServeMux` patterns, `log/slog`, and `encoding/json`. The tests start real servers on loopback ports and use raw TCP connections where an HTTP client would hide what the server does. Other tests run the compiled command as a child process and stop it with `SIGTERM`. A few tests show a default or a common mistake doing the wrong thing. Nothing here needs a network, a database, or a module outside the standard library: the "upstream" exchange-rate service is a local server started by the tests.

## What it contains

| File | What it does |
| --- | --- |
| `internal/server/server.go` | `New(handler, limits, logger)` sets every limit the zero value of `http.Server` leaves unbounded (`ReadHeaderTimeout`, `ReadTimeout`, `WriteTimeout`, `IdleTimeout`, `MaxHeaderBytes`), sends server errors to `slog`, and derives every request context from one cancellable base. `Drain(grace)` calls `Shutdown`, and if requests are still running when the grace period ends, cancels their contexts with the cause `ErrGraceExpired` and closes every connection. |
| `internal/rates/client.go` | The outbound client: its own `http.Client` (never `http.DefaultClient`) on a cloned transport with per-host connection limits; no redirects; one deadline for the whole call set with `context.WithTimeoutCause`, so a deadline, the caller going away, and other failures are told apart; a currency check before the code goes into the path; only a 200 is an answer; a 16 KiB response cap; and a check of the response's shape and range. |
| `internal/httpapi/handler.go` | `NewHandler(config)`: Go 1.22+ method and wildcard patterns; every route outside an explicit public list wrapped in bearer authentication; `http.CrossOriginProtection` in front of the routes; a tenant-scoped 404; 504 and 502 for upstream failures; a problem-details 404 for unknown paths; and a bare 500 for unexpected errors, with the detail only in the log. |
| `internal/httpapi/decode.go` | Request bodies: 415 for other media types and for any `Content-Encoding`; `http.MaxBytesReader` for 413; 408 when the server's read deadline ends a slow upload; malformed JSON, trailing data, and duplicate member names are 400; a strict schema (no unknown fields, no `null`, no strings, fractions, or booleans for integers) is 422 with every problem listed. The budget query takes exactly one known parameter. |
| `internal/httpapi/middleware.go` | Request IDs (a safe inbound value is reused, anything else is replaced), panic recovery (a 500 before the headers are sent; after that the response is aborted with `http.ErrAbortHandler`), one access-log line per request that records the route pattern rather than the URL, security headers, and the bearer check with a `WWW-Authenticate` challenge. |
| `internal/httpapi/problem.go` | RFC 9457 problem details with fixed titles and JSON Pointer field errors that never echo the submitted value, capped at 20. |
| `internal/auth`, `internal/projects`, `internal/config` | Bearer tokens stored as SHA-256 digests; a store that scopes every lookup by tenant, has a capacity, and must be closed on shutdown; and `Load(getenv)`, which validates environment variables at startup and names bad variables without their values. |
| `cmd/projects/main.go` | The entry point: loads the configuration, listens, reports ready, and on `SIGTERM` or `Ctrl-C` restores default signal handling, reports not ready, drains, closes the store, and returns an exit code. `run` takes `getenv`, the log writer, and the store constructor, so tests can drive it. |

## What the tests check

| Test file | Checks |
| --- | --- |
| `internal/httpapi/contract_test.go` (23) | Liveness is public; a walk over the route table checks that every route outside the public list answers 401 without a token; 401 is a problem with a `Bearer` challenge for missing, wrong, non-Bearer, and malformed credentials; create returns 201, a `Location`, and only public fields; unknown fields (`tenantId`), `null`, strings, floats, booleans, and out-of-range numbers are rejected, and field errors are capped; validation errors do not echo the submitted value; malformed JSON, trailing data, and duplicate names (including one written with an escape) are 400; a body over the limit is a 413, and anonymous clients are refused before it is read; other media types and compressed bodies are 415; another tenant's project, a missing one, and a malformed ID give identical 404s; unknown routes are a 404 problem; the security headers are on successes and errors; the request-ID rule; the strict budget query; a good upstream answer is converted; an upstream that never answers is a 504 after the 300 ms deadline and the outbound call is cancelled; an upstream 500, a 404 with a valid body, a wrong type, a negative or missing rate, HTML, a 100 KB body, and a redirect (which would have succeeded if followed) are 502s, logged as warnings, and not quoted; a client that disconnects cancels the upstream call and nothing is logged as an error; an unexpected error is a bare 500 whose detail is only in the log; cross-site and same-site `POST`s and a foreign `Origin` get a 403 problem before the handler runs, while same-origin, user-initiated, non-browser, and safe requests pass; the access log records the pattern `GET /projects/{id}/budget`, not the ID or a query string carrying a secret; readiness follows the process and liveness does not. |
| `internal/httpapi/limits_test.go` (1) | Through the real server: a client that stalls part-way through a body gets a 408 problem when `ReadTimeout` ends the read. |
| `internal/httpapi/middleware_test.go` (3), `decode_test.go` (2) | A panic after the headers were flushed aborts the chunked response instead of appending a 500, and `http.ErrAbortHandler` is passed on without an error log; JSON Pointer escaping; duplicate detection works on unescaped names and only at the top level; and the anti-pattern: `json.Unmarshal` keeps the last of two duplicate names and matches `"NAME"` to the `name` field, on Go 1.26 and on 1.27. |
| `internal/server/server_test.go` (13) | The production limits are set explicitly; a slowloris client and a connection that sends nothing are closed by `ReadHeaderTimeout` (with no 408); the zero-value `http.Server` keeps a slowloris connection open (the anti-pattern); a slow body is cut off by `ReadTimeout`; oversized headers get 431; an idle keep-alive connection is closed by `IdleTimeout`; a response that misses `WriteTimeout` is dropped; the drain finishes in-flight requests with `Connection: close`, does not wait for idle keep-alive connections, refuses new connections, and waits for a response that is already streaming; a connection that never sent a request holds the drain for about 5 seconds, and a shorter grace period is then reported as forced; requests still running after the grace period have their contexts cancelled with `ErrGraceExpired`. |
| `internal/rates/client_test.go` (8) | Only currency codes reach the path; the anti-pattern: `url.JoinPath("rates", "../../admin")` resolves to `/admin`, because it does not escape its arguments; the rate's bounds; only a 200 is an answer; the response cap is exact to the byte; a deadline during the headers or the body is `ErrTimeout`, and the caller cancelling is `ErrClientGone`; an unreachable upstream is `ErrUpstream`; and the anti-pattern: `http.DefaultClient` follows redirects and has no timeout. |
| `cmd/projects/main_test.go` (3) | The command, run as a child process, finishes an in-flight request after `SIGTERM` (with `Connection: close`), logs exactly `listening`, `request`, `shutting down`, `request`, `stopped`, and exits with code 0; invalid configuration exits with code 1 and names the variables but not their values; the store is closed only after the drain. |
| `auth`, `config`, `projects` unit tests (11) | Token digests and the bearer format (stored tokens of 19 and 513 characters are never matched); configuration defaults, overrides, ranges, and the loopback-only `http` rule; tenant scoping, capacity, refusal after closing, and concurrent use under the race detector. |

## Run it

Go 1.26 or newer (CI runs 1.26 and 1.27).

```bash
cd examples/go-service
gofmt -l .                    # prints nothing
go vet ./...
go test -race -count=1 ./...
```

The server tests take about 7 seconds, mostly waiting on the 5-second rule for never-used connections.

## Recorded result

On 2026-12-08 in a Linux container, all 64 tests passed with the race detector on Go 1.27.4 and on Go 1.26.0, with `go vet` and `gofmt` clean. Every server behaviour the tests measure was the same on both versions.

One hundred deliberate bugs were each run against the tests (on Go 1.27.4, without the race detector). The first run of 97 caught 88. Four survived and led to stronger tests: short bearer tokens accepted (no stored token had the wrong length), an outbound client that rejected only 5xx answers (no test sent a 404 with a valid body), and the entry point closing the store before the drain or never closing it (the order could not be observed until `run` took the store constructor). Five more had only been caught because they no longer compiled and were rewritten so they did. Three bugs were added with the duplicate-name check. All 100 were then caught. They covered token parsing and lookup, tenant scoping, capacity, configuration rules and messages, each server limit, the drain and the forced close, request-context cancellation, the outbound client's path, redirect, status, size, deadline, and cancellation rules, body media types, encodings, limits, the 408, the schema and its messages, duplicates, the query rules, JSON Pointer escaping and the error cap, request IDs, panic recovery, the access log, security headers, cross-origin protection, the 401 challenge, the 404, 502, 504, and 500 responses, readiness, and each shutdown step of the command.

## Limits

- Only HTTP/1.1 over plain TCP on loopback is exercised. TLS, HTTP/2 (and Go 1.27's `DisableClientPriority`), a reverse proxy, and a load balancer's idle timeout are not.
- `Server.MaxHeaderValueCount` (Go 1.27) is not set, because the module still builds with Go 1.26.
- Tokens are fixed digests to keep the example small; the [authentication standard](../../06-security/authentication.md) covers OpenID Connect and sessions.
- The store stands in for a database pool; no `database/sql` driver, migrations, or connection-pool limits are exercised.
- There is no rate limiting; see [API security](../../06-security/api-security.md).
- The timing tests use deadlines of 50 to 600 milliseconds with generous upper bounds; they passed repeatedly here, but a heavily loaded machine could make them slower.
