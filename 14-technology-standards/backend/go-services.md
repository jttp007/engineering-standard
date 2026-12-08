---
id: technology.backend.go-services
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-08
next_review: 2027-06-08
---
# Go services

## Version context

Checked 2026-12-08:

- **Supported releases.** Go 1.27.4 and 1.26.11 (both 10 November 2026) are current. Each major release is supported until two newer major releases exist, so 1.25 is no longer supported and 1.26 stops receiving fixes when Go 1.28 ships (expected February 2027). Language rules for Go code in general are in [Go](../languages/go.md).
- **Patch releases carry server fixes.** Almost every point release in 2026 fixed security issues, many of them in `net/http`. Go 1.27.2 and 1.26.9 (8 October 2026) fixed fifteen, including HTTP/1 servers desynchronising after a successful `CONNECT` (CVE-2026-94439), excessive CPU on `Range` headers with many ranges (CVE-2026-78667, now capped at 200), and several HTTP/2 denial-of-service and smuggling issues. Build with the latest patch of a supported release and rebuild when a new one ships.
- **Go 1.27 changes that affect services:**
  - `encoding/json` is now backed by the `encoding/json/v2` implementation, but the v1 API keeps v1 behaviour: the example's tests show duplicate member names still accepted (the last wins) and struct fields still matched without regard to case on both 1.26 and 1.27. The new `encoding/json/v2` rejects duplicate names and invalid UTF-8 by default; `GOEXPERIMENT=nojsonv2` restores the old implementation for now.
  - `Server.MaxHeaderValueCount` limits how many header values a server accepts (falling back to `DefaultMaxHeaderValueCount`).
  - The HTTP/2 server honours client priority signals (RFC 9218) unless `Server.DisableClientPriority` is set, and an HTTP/1 client `Response.Body` drains unread content on close, up to a limit.
- **Features from earlier releases the example relies on:** method and wildcard patterns in `ServeMux` (1.22), `Request.Pattern` for logging the matched route (1.23), `crypto/rand.Text` for identifiers (1.24), and `http.CrossOriginProtection` (1.25). Since Go 1.25 the runtime also sets `GOMAXPROCS` from the container's CPU limit.
- The tested example is [`examples/go-service`](../../examples/go-service/README.md): standard library only, 64 tests run with the race detector on Go 1.26.0 and 1.27.4 here; CI runs the latest 1.26 and 1.27.

## Recommended architecture and structure

- One `cmd/<service>/main.go` per binary. `main` only calls `os.Exit(run(ctx, getenv, stdout, ...))`; `run` reads configuration, opens dependencies, serves, handles signals, and returns an exit code, so tests can drive it in-process and deferred cleanup always runs.
- Put everything else under `internal/`: an HTTP package that builds the handler (`NewHandler(config) http.Handler`, with no listening and no globals), a server package that owns limits and shutdown, and packages for domain logic, storage, and each outbound client. Domain packages do not import `net/http`.
- Pass dependencies explicitly in a config struct. Avoid package-level mutable state and `init` functions with side effects; both make tests order-dependent.
- Prefer the standard library's `ServeMux` for routing. Add a router or RPC framework only for a contract it provides (gRPC, generated OpenAPI handlers), and keep generated code in its own package.
- Keep the route table as data (method, pattern, public or not) so tests can walk it.

## Conventions and dependencies

- `gofmt`, `go vet`, and `go test -race` in CI. Set the `go` directive in `go.mod` to the oldest supported release you build with, and pin CI with `GOTOOLCHAIN=local` so the toolchain under test is the one installed.
- Run `govulncheck` in CI; it reports only vulnerabilities in code the binary can reach.
- Take `context.Context` as the first parameter of anything that does I/O, and use the request's context in handlers. Use `context.WithTimeoutCause` for deadlines so callers can tell "our deadline passed" from "the client went away".
- Wrap errors with `%w`, compare with `errors.Is` and `errors.As`, and export sentinel errors for the cases callers handle (`ErrTimeout`, `ErrClientGone`).
- Log with `log/slog`'s JSON handler: one object per line, a request ID on every entry, and `r.Pattern` (the route) instead of `r.URL`, whose query string can carry secrets. Send `http.Server.ErrorLog` to the same logger.
- Validate configuration once at startup and report the names of bad variables, never their values.

## Security requirements

- **Never serve with a zero-value `http.Server`** (`http.ListenAndServe` creates one). It has no timeouts: the example's test keeps a slowloris connection open indefinitely. Set every limit:
  - `ReadHeaderTimeout` closes slowloris connections and connections that send nothing. It closes them without a 408.
  - `ReadTimeout` bounds the whole request, body included. When it ends a body read, the error matches `os.ErrDeadlineExceeded` and the handler can still answer 408.
  - `WriteTimeout` drops a response that is not finished in time; it does not stop the handler, so handlers still need the request context.
  - `IdleTimeout` falls back to `ReadTimeout` when zero; set it explicitly.
  - `MaxHeaderBytes`: `net/http` allows 4096 bytes beyond it before answering 431. On Go 1.27, also consider `MaxHeaderValueCount`.
- **Request bodies.** Check the media type, refuse any `Content-Encoding` (`net/http` never decompresses request bodies), wrap the body in `http.MaxBytesReader`, and read it only after authentication. Do not treat `json.Unmarshal` into a struct as validation: the v1 API ignores unknown fields unless `DisallowUnknownFields` is set, keeps the last of duplicate names, matches names without regard to case, and leaves a map nil, without an error, when the body is `null`. Parse into `map[string]json.RawMessage` (or tokens) and check each member, reject duplicates as the example does, or use `encoding/json/v2` once Go 1.27 is the minimum.
- **Authentication and authorization.** Wrap every route outside an explicit public list, test it by walking the route table, and scope every lookup by tenant or owner with identical 404s. Follow the [authorization standard](../../06-security/authorization.md).
- **Cross-site requests.** `http.CrossOriginProtection` refuses cross-origin unsafe requests using `Sec-Fetch-Site` and `Origin`. It is required when browsers send cookies, and cheap defence in depth otherwise; give it a deny handler that returns your error format.
- **Outbound calls.** Never use `http.DefaultClient` or `http.Get`: the example's test shows it has no timeout and follows redirects. Use a client with `CheckRedirect` returning `http.ErrUseLastResponse` (or a per-hop allow list, per [API security](../../06-security/api-security.md)), a context deadline for the whole call, `io.LimitReader` on the body, and a check of the status and shape. `url.JoinPath` does not escape its arguments: `JoinPath("rates", "../../admin")` resolves to `/admin`. Validate path segments or escape them with `url.PathEscape`.
- **Panics.** `net/http` recovers a panicking handler by closing the connection and logging a stack trace; the client gets no response. Recover in middleware to answer 500 when nothing has been written; after the headers are sent, panic with `http.ErrAbortHandler` so the response is visibly cut short rather than completed with an error appended.
- **Errors and secrets.** Return RFC 9457 problem details with fixed titles and no echoed input; log the detail with the request ID. Store token digests, not tokens. Never mount `net/http/pprof` on the public listener: importing it registers handlers on `http.DefaultServeMux`.

## Testing strategy

- Use `httptest.NewServer` or a real listener on port 0 and the standard client; use `net.Dial` for slow or malformed requests a client will not send.
- Test every limit and every shutdown step with real connections, including the anti-patterns (the zero-value server, `DefaultClient`, `JoinPath`) so a reader can see why the code is written as it is.
- Run the binary's `run` function in a child process (re-execute the test binary from `TestMain` with an environment variable) to test signals, exit codes, and log order.
- Run everything with `-race` and `-count=1`. A test that coordinates goroutines must not call `t.Fatal` from them; return errors to the test goroutine.
- Run the suite on every supported Go release in CI.

## Performance considerations

- `http.Transport`'s default `MaxIdleConnsPerHost` is 2, so a busy client to one upstream opens and closes connections constantly. Clone the default transport and set `MaxIdleConnsPerHost` and `MaxConnsPerHost` from the expected concurrency.
- Bound concurrency explicitly: worker pools, semaphores, and `database/sql`'s `SetMaxOpenConns`, `SetMaxIdleConns`, and `SetConnMaxLifetime`, sized against the database's limit times the number of replicas.
- Set `GOMEMLIMIT` a little below the container's memory limit so the garbage collector works harder before the kernel kills the process.
- Keep `IdleTimeout` above the load balancer's idle timeout (60 seconds on many) so the balancer closes idle connections first.
- Profile with `pprof` on a separate, internal listener, and benchmark with `testing.B` before optimising.

## Deployment standards

- Build static, reproducible binaries (`CGO_ENABLED=0 go build -trimpath`) into a minimal image that runs as a non-root user, and run the binary directly so it receives `SIGTERM`.
- Shutdown sequence, tested in the example:
  1. `signal.NotifyContext` for `SIGTERM` and `os.Interrupt`; after the first signal call `stop()` so a second one ends the process.
  2. Report not ready, and wait for the load balancer to stop routing if the platform needs it.
  3. `Server.Shutdown` with a grace period shorter than the platform's kill timeout. In-flight responses get `Connection: close` and idle connections are closed.
  4. If the grace period runs out, cancel the remaining request contexts (derive them from a cancellable `BaseContext`) and call `Close`.
  5. Close pools and stores only after the server has drained, then exit.
- A connection that has not sent a request counts as idle only after 5 seconds, so a pre-opened connection (a browser preconnect, a proxy's spare connection) holds `Shutdown` for about 5 seconds. Use a grace period of 10 seconds or more, or expect forced closes.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Keep middleware ordering explicit (request ID and logging, security headers, cross-origin protection, routing, then per-route authentication) and preserve `context.Context` cancellation across handlers and downstream work. Set `database/sql` pool limits from replica and worker totals; `sql.DB` is a pool manager, not one connection. Treat gRPC client deadlines and cancellation as end-to-end budgets and check cancellation in long handlers.

## Common anti-patterns

- `http.ListenAndServe(addr, handler)` or any `http.Server` without timeouts.
- `http.Get`, `http.DefaultClient`, or a client without a deadline, redirect policy, and response cap.
- `url.JoinPath` or string concatenation with unvalidated path segments.
- `json.Unmarshal` into a struct as the only input validation.
- Logging `r.URL.String()` or request bodies.
- `log.Fatal` or `os.Exit` outside `main`, which skips deferred cleanup.
- Handlers that ignore `r.Context()`, and goroutines started per request without a bound or a way to stop.
- Importing `net/http/pprof` in a binary that serves `http.DefaultServeMux` publicly.
- `Shutdown` without a deadline, or closing the database before the server has drained.
- Running a Go release that is out of support, or an old patch of a supported one.

## Production readiness checklist

- [ ] Latest patch of Go 1.27 or 1.26; `govulncheck` clean; CI runs both releases with `-race`.
- [ ] Every `http.Server` limit set explicitly and tested; `ErrorLog` routed to `slog`.
- [ ] Bodies: media type, no encodings, `MaxBytesReader`, strict member-by-member validation including duplicates.
- [ ] Authentication on every non-public route, with a route-walk test; tenant-scoped lookups with identical 404s.
- [ ] Cross-origin protection and security headers on every response.
- [ ] Outbound clients: own transport limits, no redirects, deadline with cause, response cap, validated path segments.
- [ ] Panic recovery that answers 500 or aborts; problem details without echoed input.
- [ ] Shutdown: not ready, drain with a grace period of 10 seconds or more, forced close with context cancellation, dependencies closed last; tested in a child process.
- [ ] Static non-root image; `GOMEMLIMIT` set; pprof only on an internal listener.

## Implementation examples

From [`examples/go-service`](../../examples/go-service/README.md). Every limit is set, and request contexts derive from a base the drain can cancel:

```go
base, cancel := context.WithCancelCause(context.Background())
srv := &http.Server{
	Handler:           handler,
	ReadHeaderTimeout: 10 * time.Second,
	ReadTimeout:       30 * time.Second,
	WriteTimeout:      30 * time.Second,
	IdleTimeout:       65 * time.Second,
	MaxHeaderBytes:    16 << 10,
	ErrorLog:          slog.NewLogLogger(logger.Handler(), slog.LevelWarn),
	BaseContext:       func(net.Listener) context.Context { return base },
}

// Drain:
ctx, stop := context.WithTimeout(context.Background(), grace)
defer stop()
if err := srv.Shutdown(ctx); errors.Is(err, context.DeadlineExceeded) {
	cancel(ErrGraceExpired) // requests still running see the cause
	return true, srv.Close()
}
```

An outbound call with one deadline whose cause tells a timeout from a client that went away:

```go
ctx, cancel := context.WithTimeoutCause(ctx, c.timeout, errDeadline)
defer cancel()
req, _ := http.NewRequestWithContext(ctx, http.MethodGet,
	c.base.JoinPath("rates", currency).String(), nil) // currency already matched ^[A-Z]{3}$
resp, err := c.http.Do(req) // CheckRedirect returns http.ErrUseLastResponse
if err != nil {
	switch {
	case errors.Is(context.Cause(ctx), errDeadline):
		return 0, fmt.Errorf("%w: %w", ErrTimeout, err)
	case ctx.Err() != nil:
		return 0, fmt.Errorf("%w: %w", ErrClientGone, err)
	}
	return 0, fmt.Errorf("%w: %w", ErrUpstream, err)
}
defer resp.Body.Close()
body, err := io.ReadAll(io.LimitReader(resp.Body, MaxResponseBytes+1))
```

The tests measured the same server behaviour on Go 1.26.0 and 1.27.4: a never-used connection held `Shutdown` for about 5 seconds on both, and a grace period of 1 second was reported as forced because of it.

## References

- [Go release history](https://go.dev/doc/devel/release) and release policy (checked 2026-12-08)
- [Go 1.27 release notes](https://go.dev/doc/go1.27) (checked 2026-12-08)
- [Go 1.27.2 and 1.26.9 security release announcement](https://groups.google.com/g/golang-dev/c/DaXYwdKVkRA) (8 October 2026; checked 2026-12-08)
- [`net/http` package documentation](https://pkg.go.dev/net/http) (reviewed 2026-12-08)
- [Go vulnerability management and `govulncheck`](https://go.dev/doc/security/vuln/)
- [gRPC documentation](https://grpc.io/docs/)
- [Go service example](../../examples/go-service/README.md)

## Last reviewed

2026-12-08. Versions and security releases checked on that date; the example ran on Go 1.26.0 and 1.27.4. Review again when Go 1.28 ships (expected February 2027) and when a point release fixes `net/http`.
