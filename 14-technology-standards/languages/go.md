---
id: technology.language.go
status: draft
owner: Go Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Go

## Version context

- Status on 2026-12-07 (go.dev/doc/devel/release): **Go 1.27** is the latest major release (1.27.4) and **Go 1.26** is still supported (1.26.11). Each major release is supported until there are two newer major releases, so 1.25 stopped receiving fixes when 1.27 shipped. Plan an upgrade every six months, after the second minor release of the new line.
- The `go` line in `go.mod` is the minimum language version, and since Go 1.21 it is enforced: an older toolchain refuses the module, and with the default `GOTOOLCHAIN=auto` a newer toolchain is downloaded. Pin the exact toolchain your builds use (a `toolchain` line, the CI setup step, or the container image) so builds do not silently change compilers, and set `GOTOOLCHAIN=local` where downloads are not allowed.
- Tested versions: Go 1.26.0 (the module minimum) and Go 1.27.4, both with the race detector, plus `gofmt` and `go vet` (see [language examples](../../examples/languages/README.md)).

## Recommended architecture and structure

- One module per deployable unit; packages are named for what they provide, not `util` or `common`. Put code that must not be imported by other modules under `internal/`, and entry points under `cmd/<name>/` when there is more than one binary. Do not copy a layered enterprise folder tree without a domain reason.
- Define small interfaces where they are consumed, not where they are implemented. Accept interfaces, return concrete types.
- Keep pure decision logic (parsers, validators, pricing) in functions with no I/O, so it can be tested with tables. Pass dependencies explicitly; avoid package-level mutable state and `init()` side effects.
- Pass `context.Context` as the first parameter of every call that does I/O or may block, and never store it in a struct.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Service-level rules (server timeouts, graceful shutdown, middleware) are in the [Go services guide](../backend/go-services.md).

## Conventions

- Run `gofmt` (or `goimports`) and `go vet` in CI and fail on any output. Add `staticcheck` for wider checks.
- Errors are values: wrap with `fmt.Errorf("load user: %w", err)` and test with `errors.Is` and `errors.As`. Export sentinel errors (`var ErrTooLarge = errors.New(...)`) only when callers need to branch on them. Do not `panic` for operational failures, and do not log and return the same error.
- `len(s)` on a string counts **bytes**, not characters. Use `utf8.RuneCountInString` for user-visible limits (a shared vector of 80 emoji fails a byte-length check) and `unicode.Is(unicode.Cc, r)` for control characters.
- Integer arithmetic wraps silently. `maxBytes+1` with `maxBytes = math.MaxInt64` becomes negative; the example's `FetchJSON` originally did this and read nothing, which a test now covers.
- Decode JSON into `any` or a struct and validate after decoding: `encoding/json` ignores unknown fields unless you call `Decoder.DisallowUnknownFields`, and when it decodes into a struct, a missing field and `null` look the same (both leave the zero value or `nil`). The example decodes into `map[string]any` and checks presence explicitly.
- Writing to a nil map panics; ranging over a nil map or slice does not. Every goroutine needs a clear owner and a way to stop (a cancelled context or a closed channel).

## Dependencies and security

- Commit `go.mod` and `go.sum`; build with `-mod=readonly` (the default) so CI fails when they are out of date. Run `govulncheck ./...`, which reports only vulnerabilities in code you actually call.
- `http.DefaultClient` and a zero `http.Client` have **no timeout**. Set a deadline per request with `context.WithTimeout`, bound the body with `io.LimitReader` (client) or `http.MaxBytesReader` (server), and decide about redirects: the client follows up to 10 by default, which can turn an allowlisted URL into a request to an internal address. The example returns `http.ErrUseLastResponse` from `CheckRedirect`.
- Use `database/sql` placeholders (`$1` for PostgreSQL, `?` for MySQL and SQLite), never string formatting ([database baseline](../../05-databases/database-baseline.md)). Use `html/template` for HTML, not `text/template`. Use `crypto/rand` for tokens and `crypto/subtle.ConstantTimeCompare` for secrets.
- Run commands with `exec.CommandContext(ctx, name, args...)`; never `sh -c` with user input.

## Testing and performance

- Write table-driven tests with `t.Run` subtests; the example runs the 26 shared vectors as subtests. Use `net/http/httptest` for HTTP clients and servers, `t.TempDir()` for files, and `t.Cleanup` for teardown.
- Run `go test -race ./...` in CI. Add fuzz tests (`func FuzzX(f *testing.F)`, run with `go test -fuzz`) for parsers of untrusted input.
- Test that bounds really bound: a finite oversized body still passed when `io.LimitReader` was removed, because `io.ReadAll` simply read it all. Only a test with an **endless** body that counts bytes served caught the mutation.
- Measure before optimizing: benchmarks (`testing.B`, `b.Loop()` since Go 1.24), `pprof` for CPU and memory, and the execution tracer for latency. Preallocate slices when the size is known. Since Go 1.25 the runtime sets `GOMAXPROCS` from the container CPU limit; set `GOMEMLIMIT` near the container memory limit.

## Deployment and anti-patterns

- Build static binaries (`CGO_ENABLED=0 go build -trimpath`) into a minimal non-root image. Handle `SIGTERM` with `signal.NotifyContext` and `http.Server.Shutdown` so in-flight requests finish. Set server timeouts (`ReadHeaderTimeout` at least).
- Anti-patterns: HTTP calls without a deadline; `io.ReadAll` on an untrusted body; following redirects to unchecked hosts; ignored errors (`_ = f.Close()` on a write path); goroutines without a stop signal; `panic` for validation; string-built SQL; global mutable state; byte length used for user-visible text limits.

## Production readiness

- [ ] Toolchain pinned and inside the support window; `go.sum` committed; `govulncheck` clean.
- [ ] `gofmt`, `go vet`, and tests with `-race` pass in CI; parsers of untrusted input have fuzz tests.
- [ ] Every outbound call has a deadline, a body limit, and an explicit redirect policy.
- [ ] Server timeouts, graceful shutdown, and memory limit set; image runs as non-root.
- [ ] Errors wrapped with context and logged once at the boundary.

## Implementation example

```go
// Read one byte past the limit so "exactly max" and "too large" differ; avoid overflow at MaxInt64.
limit := maxBytes
if limit < math.MaxInt64 {
	limit++
}
body, err := io.ReadAll(io.LimitReader(resp.Body, limit))
if err != nil {
	return nil, fmt.Errorf("read body: %w", err)
}
if int64(len(body)) > maxBytes {
	return nil, ErrTooLarge
}
```

The full `FetchJSON` (deadline, no redirects, size limit) and the shared-vector parser are in [`examples/languages/go`](../../examples/languages/README.md): 8 test functions plus 26 vector subtests pass with `-race` on Go 1.26.0 and 1.27.4. Counting bytes instead of runes, removing the `LimitReader`, following redirects, and the `MaxInt64` overflow each failed a test.

## References

- [Go release history](https://go.dev/doc/devel/release) and [release policy](https://go.dev/doc/devel/release#policy); checked 2026-12-07.
- [Go toolchains](https://go.dev/doc/toolchain) (`go` and `toolchain` lines, `GOTOOLCHAIN`).
- [Effective Go](https://go.dev/doc/effective_go) and [Go Code Review Comments](https://go.dev/wiki/CodeReviewComments).
- [net/http](https://pkg.go.dev/net/http) (`Client.CheckRedirect`, `MaxBytesReader`) and [io.LimitReader](https://pkg.go.dev/io#LimitReader).
- [Go security best practices](https://go.dev/doc/security/best-practices) and [govulncheck](https://pkg.go.dev/golang.org/x/vuln/cmd/govulncheck).
- [Go fuzzing](https://go.dev/doc/security/fuzz/) and [data race detector](https://go.dev/doc/articles/race_detector).
- Executable evidence: [language examples](../../examples/languages/README.md).

## Last reviewed

2026-12-07
