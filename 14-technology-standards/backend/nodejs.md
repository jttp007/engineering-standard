---
id: technology.backend.nodejs
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Node.js services

## Version context

Checked 2026-12-07:

- **Supported lines.** Node.js 26 entered long-term support (LTS) on 28 October 2026 with 26.13.0; 26.14.0 is current, and the line reaches end of life in April 2029. Node.js 24 is in maintenance LTS until April 2028, and Node.js 22 until April 2027, so plan the move off 22 now. Odd-numbered "Current" lines are not for production.
- **New release schedule.** From Node.js 27, there is one major release a year (in April) and every release becomes LTS, with 36 months of support in total. Node.js 27 has been in an Alpha channel since October 2026; Alpha releases may still contain breaking changes and are not for production. 27.0.0 is planned for April 2027.
- **HTTP server defaults are not a contract.** Documented defaults are a 300-second `requestTimeout` (since Node.js 18), a `headersTimeout` of 60 seconds or the request timeout if lower, and a 5-second `keepAliveTimeout`; a change merged into the Node.js development branch in April 2026 raises the keep-alive default to 65 seconds. Node.js 22.23.5 also waits `keepAliveTimeoutBuffer` (1 second) beyond the advertised keep-alive timeout before closing. Set every limit explicitly so an upgrade does not change them.
- **TypeScript.** Node.js 22.18 and newer run TypeScript files directly by stripping types, which works only for erasable syntax. Code that uses decorators with metadata (NestJS) or parameter properties must be compiled; TypeScript 7.0 (8 July 2026), the native compiler, still compiles legacy decorators with `emitDecoratorMetadata`.
- The tested example is [`examples/node-web`](../../examples/node-web/README.md): one API built with [Express](express.md) and with [NestJS](nestjs.md), plus server-limit, shutdown, and process tests. It ran on Node.js 22.23.5 here; CI runs it on Node.js 22, 24, and 26.

## Recommended architecture and structure

- Separate building the application from running the process. A factory (`createApp(config)`) returns a request handler and has no side effects; one entry point (`main.ts`) reads configuration, creates the HTTP server, listens, and handles signals. Tests create the app with test configuration and real sockets on port 0.
- Keep domain code free of the web framework. The example runs the same store, schemas, authentication, and outbound client under Express and NestJS, and one contract test suite checks both.
- Use ES modules (`"type": "module"`) for new packages. NestJS 12 and many libraries now ship ES modules only; CommonJS code can still load them through `require(esm)` on Node.js 20.19+ and 22.12+.
- Open process-wide resources (database pools, HTTP agents, queues) once in the entry point, and close them during shutdown after HTTP has drained.
- Library code never calls `process.exit()`. Only the entry point decides how the process ends.

## Conventions and dependencies

- Declare `engines.node`, commit the lock file, install with `npm ci`, and pin exact versions for applications. Check transitive packages that matter for security with `npm ls <name>`; the body-parser fix below arrived through Express's dependency.
- Validate configuration once at startup with a schema, and fail with the names of the bad variables, never their values. Parse numbers strictly: before body-parser 2.3.0 and 1.20.6, an invalid `limit` value (an unparsable string or `NaN`) silently turned the size check off (CVE-2026-12590).
- Use `async`/`await` throughout and pass an `AbortSignal` to every outbound call. Combine a deadline (`AbortSignal.timeout(ms)`) with the caller's disconnect signal (`AbortSignal.any([...])`), so work stops when either ends.
- Leave Node.js's default for unhandled promise rejections (since Node.js 15 the process exits). Do not install an `unhandledRejection` handler that logs and carries on; let the supervisor restart a process in an unknown state.
- Log one JSON object per line to stdout, with a request ID. Log route patterns, not URLs, because query strings can carry secrets.

## Security requirements

- **Set HTTP server limits explicitly**: `headersTimeout`, `requestTimeout`, `keepAliveTimeout`, `connectionsCheckingInterval`, `maxHeaderSize`, and `maxRequestsPerSocket`. The example's tests show a slowloris client getting 408, a silent connection and a slow body being cut off, and oversized headers getting 431.
- **Bound outbound calls.** One deadline for connecting, headers, and body; `redirect: "error"` (or revalidate each hop, per [API security](../../06-security/api-security.md)); a cap on the response size; and a schema check of the response. In the tests, a redirect (which would have succeeded if followed) and a 100 KB response both become a 502.
- **Parse bodies late and small.** Authenticate before parsing, set a size limit, and turn off decompression (`inflate: false`) unless clients need to send compressed bodies. CVE-2026-111181 (CVSS 7.5, published 23 October 2026) let one compressed request with trailing bytes crash any process using body-parser with default options, with no authentication or matching route needed; it is fixed in body-parser 2.4.0 and 1.20.9.
- **Store token digests**, not tokens, and look them up by digest. Compare any other secret with `crypto.timingSafeEqual`.
- **Never return internal errors.** Map errors to RFC 9457 problem details with fixed titles; parser messages can quote the request body.
- Apply the [security baseline](../../06-security/security-baseline.md) and [secrets management](../../06-security/secrets-management.md) rules: run as a non-root user, keep secrets out of images and logs, and rebuild images when Node.js publishes a security release.

## Testing strategy

- Use `node:test` with real servers on port 0 and the built-in `fetch`; raw `net` sockets for requests `fetch` will not send (slow or malformed headers); and child processes for signals and exit codes.
- Set `--test-timeout` so a hung test fails instead of stalling CI.
- Test timeouts, body limits, shutdown with in-flight and idle connections, outbound deadlines and cancellation, and configuration failures, not only the happy path.
- When two implementations must behave the same (a framework migration, Express beside NestJS), run one contract suite against both.
- Run the suite on every supported Node.js line in CI.

## Performance considerations

- Keep synchronous CPU work and synchronous file or network calls out of request handlers; move measured CPU-heavy work to worker threads or another service. The example does not measure event-loop delay; `perf_hooks.monitorEventLoopDelay()` is the built-in tool.
- Make the keep-alive timeout longer than the load balancer's idle timeout (60 seconds on many load balancers), so the balancer closes idle connections first and does not send a request on a socket Node.js is closing.
- Size database pools per process, and multiply by the number of processes when checking the database's connection limit.
- Bound every queue and cache; an unbounded `Map` keyed by client data is a memory leak an attacker controls. The example's rate limiter forgets the oldest client when full.

## Deployment standards

- Start `node` directly as the container command, not through `npm start`, so signals reach the process; use an init process if the image needs one.
- On `SIGTERM`: report not ready, wait for the load balancer to stop routing (for example a Kubernetes `preStop` delay), stop accepting connections, let in-flight requests finish within a grace period shorter than the platform's kill timeout (30 seconds by default in Kubernetes), close pools, and exit.
- Do not rely on `server.close()` alone. It waits for keep-alive connections to time out, and on Node.js 22.23.5 and 24.22.3 the example's tests show that it also stops the header-timeout checks, so a connection that was opened but never used keeps it waiting indefinitely (Node.js 26.13.1 closes such a connection). Close idle connections, answer in-flight requests with `Connection: close`, destroy never-used connections, and force-close what remains after the grace period.
- Expose liveness and readiness separately; readiness fails during startup and shutdown.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md) rules. In Node.js, pass an `AbortSignal` through outbound HTTP, database, and queue calls where the client supports it, set server timeouts for the deployment, and stop accepting work before draining active connections. Never use an unbounded promise queue as a substitute for backpressure.

## Common anti-patterns

- Relying on default server timeouts, or leaving `requestTimeout` at 0.
- `server.close()` as the whole shutdown, or `process.exit()` while requests are still running.
- `fetch` without a deadline, following redirects to arbitrary hosts, or reading an unbounded response.
- Parsing request bodies before authentication, without a limit, or with decompression nobody needs.
- An `unhandledRejection` handler that keeps the process running.
- Floating dependency ranges in an application, or no lock file.
- Logging full URLs, headers, or request bodies.
- Running an odd-numbered or Alpha release in production.

## Production readiness checklist

- [ ] Node.js 24 or 26 LTS in production, with a plan for lines that end in April 2027 (22) and April 2028 (24).
- [ ] `engines`, lock file, and `npm ci`; body-parser 2.4.0 or 1.20.9 or newer in the installed tree.
- [ ] Configuration validated at startup; errors name variables only.
- [ ] Every HTTP server limit set explicitly and tested.
- [ ] Every outbound call has a deadline, a redirect policy, a response size cap, and cancellation on client disconnect.
- [ ] Bodies parsed after authentication, with a limit and without unneeded decompression.
- [ ] Errors mapped to problem details; details only in logs.
- [ ] `SIGTERM` drains in-flight requests, handles idle and never-used connections, has a forced deadline, and closes pools; tested with a child process.
- [ ] Liveness and readiness endpoints; structured logs with request IDs.
- [ ] CI runs on every supported Node.js line.

## Implementation examples

From [`examples/node-web`](../../examples/node-web/README.md). Every limit is set when the server is created:

```typescript
const server = createServer(
  {
    headersTimeout: 10_000,
    requestTimeout: 30_000,
    keepAliveTimeout: 65_000,
    connectionsCheckingInterval: 1_000,
    maxHeaderSize: 16 * 1024,
  },
  app,
);
server.maxRequestsPerSocket = 1_000;
```

An outbound call with one deadline that also stops when the client goes away:

```typescript
const deadline = AbortSignal.timeout(options.timeoutMs);
const signal = AbortSignal.any([deadline, clientGoneSignal(res)]);
const response = await fetch(url, { signal, redirect: "error" });
```

A test shows why `server.close()` is not enough on the older LTS lines: with a 300 ms header timeout, a connection that sends nothing is closed after about 300 ms while the server is open, but on Node.js 22 and 24, after `server.close()`, the same connection is still open 700 ms later and the close callback has not run. On Node.js 26.13.1 it is closed. The example's `closeGracefully` finishes in under 500 ms on all three.

## References

- [Node.js HTTP documentation](https://nodejs.org/docs/latest/api/http.html) and [server reference](https://beta.docs.nodejs.org/http/Server) (checked 2026-12-07)
- [Evolving the Node.js release schedule](https://nodejs.org/en/blog/announcements/evolving-the-nodejs-release-schedule) and [Node.js releases](https://nodejs.org/about/releases/) (checked 2026-12-07)
- [Node.js 26.13.0 LTS release notice](https://nodejs.org/en/blog/release/v26.13.0/) (reviewed 2026-12-06)
- [Node.js changelog, week of 20 April 2026](https://kt3k.github.io/changelog/nodejs/node/2026-W17) (keep-alive default change; checked 2026-12-07)
- [CVE-2026-111181 advisory](https://advisories.gitlab.com/npm/body-parser/CVE-2026-111181/) and [Express security release of 31 July 2026](https://expressjs.com/it/blog/2026-07-31-security-releases) (CVE-2026-12590; checked 2026-12-07)
- [Announcing TypeScript 7.0](https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/) (checked 2026-12-07)
- [Node.js web framework examples](../../examples/node-web/README.md)

## Last reviewed

2026-12-07. Versions, schedules, and advisories checked on that date; the example ran on Node.js 22.23.5. Review again when a Node.js LTS line starts or ends, and when Node.js 27.0.0 ships in April 2027.
