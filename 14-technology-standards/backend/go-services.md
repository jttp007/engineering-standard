---
id: technology.backend.go-services
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-05
next_review: 2027-06-05
---
# Go services

## Version context

Use the Go service guidance in languages/go.md. Pin module toolchain and deployment base; verify net/http and framework behavior against that version.

## Architecture and structure

Prefer standard library net/http for simple services and adopt a router/RPC framework when it provides a needed contract or middleware. Keep cmd entry point, internal application packages, and transport adapters clear. Separate generated API code from domain code.

## Conventions and dependencies

Follow gofmt, module versioning, context propagation, explicit interfaces, and error wrapping. Pin protobuf/gRPC generators and review generated diffs. Avoid framework lock-in in core domain rules.

## Security and testing

Set TLS at the service or trusted proxy boundary, authenticate service identity, authorize each operation, validate protobuf/JSON input, and cap message/body size. Test handler, contract, middleware, database, deadlines, and graceful shutdown. Run race checks for shared state.

## Performance and deployment

Bound goroutines, DB pools, HTTP transports, and queue workers. Set ReadHeaderTimeout, idle/request timeouts, and max body limits where applicable. Use pprof only behind controlled access. Build minimal, reproducible, non-root artifacts.

## Anti-patterns and production readiness

Avoid default unbounded server behavior, ignored context, leaked goroutines, public pprof, and retried non-idempotent RPCs. Verify limits, auth, observability, signals, race-sensitive tests, and build target.

## References

- Go net/http: https://pkg.go.dev/net/http
- gRPC documentation: https://grpc.io/docs/
- Go release policy: https://go.dev/doc/devel/release

## Last reviewed

2026-12-05
