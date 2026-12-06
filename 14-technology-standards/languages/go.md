---
id: technology.language.go
status: draft
owner: Go Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Go

## Version context

Declare the Go toolchain version in go.mod and CI. Check the official Go release policy and dependency compatibility on upgrades.

## Recommended architecture and structure

Keep packages cohesive and small. Use internal for implementation that must not be imported outside the module; use cmd for executable entry points when multiple binaries exist. Avoid mirroring a large enterprise layer tree without domain need.

## Conventions

Run gofmt and go vet. Keep interfaces consumer-owned and small. Propagate context.Context from request entry points for cancellation and deadlines. Return errors with useful wrapping; do not panic for ordinary operational failure.

## Implementation example

Pass a bounded context through database I/O. Placeholder syntax is driver-specific; this example uses PostgreSQL syntax.

    func loadUser(ctx context.Context, db *sql.DB, id int64) (User, error) {
        queryCtx, cancel := context.WithTimeout(ctx, 2*time.Second)
        defer cancel()
        var user User
        err := db.QueryRowContext(queryCtx,
            "SELECT id, email FROM users WHERE id = $1", id,
        ).Scan(&user.ID, &user.Email)
        if errors.Is(err, sql.ErrNoRows) {
            return User{}, ErrNotFound
        }
        return user, err
    }

## Dependencies and security

Use Go modules and review go.sum changes, license, maintenance, and advisories. Keep crypto to standard or reviewed libraries. Validate input, use parameterized SQL, enforce authorization, and avoid leaking internal error details.

## Testing and performance

Use go test, table-driven cases where they improve clarity, race detection for concurrent code, and fuzzing for parsers where useful. Benchmark representative hot paths and use pprof before tuning. Bound goroutines and channels; provide cancellation and backpressure.

## Deployment and anti-patterns

Build reproducibly for the target OS/architecture, run a minimal non-root image, expose readiness separately from liveness, and shut down gracefully. Avoid goroutine leaks, package-global mutable state, ignored errors, and interfaces with one implementation created only for mocking.

## Production readiness

- [ ] Toolchain and module versions are pinned
- [ ] Tests, vet, race-sensitive checks, and build pass in CI
- [ ] Context cancellation and resource bounds are implemented
- [ ] Image, identity, health checks, and shutdown are reviewed

## References

- Go documentation: https://go.dev/doc/
- Go release policy: https://go.dev/doc/devel/release
- Effective Go: https://go.dev/doc/effective_go

## Last reviewed

2026-12-05
