# Node.js web framework examples

Executable evidence for the [Node.js](../../14-technology-standards/backend/nodejs.md), [Express](../../14-technology-standards/backend/express.md), and [NestJS](../../14-technology-standards/backend/nestjs.md) guides. One small API (tenant-scoped projects with an exchange-rate lookup) is built twice, once with Express 5 and once with NestJS 12 on its Express adapter, and the same HTTP contract tests run against both. Other tests check the Node.js HTTP server's timeouts and graceful shutdown on real sockets, and start each entry point as a child process and stop it with `SIGTERM`. A few tests show a default or a common mistake doing the wrong thing. Nothing here needs a network or a database: the "upstream" exchange-rate service is a local server started by the tests.

## What it contains

| File | What it does |
| --- | --- |
| `src/shared/server.ts` | `createHttpServer(handler, limits)` sets every Node.js server limit explicitly (header and request timeouts, keep-alive timeout, timeout check interval, header size, requests per socket); `applyLimits` and `trackConnections` do the same for a server a framework created; `closeGracefully(server, graceMs)` stops accepting connections, answers in-flight requests with `Connection: close`, closes idle and never-used connections, and destroys what is left after the grace period. |
| `src/shared/upstream.ts` | `fetchExchangeRate` calls the upstream with `fetch`, one deadline for the whole call (`AbortSignal.timeout`), the client's own disconnect signal combined with `AbortSignal.any`, `redirect: "error"`, a 16 KiB response cap, and a zod check of the response. |
| `src/shared/` (other files) | Bearer tokens stored as SHA-256 digests; a store that scopes every lookup by tenant and must be closed on shutdown; strict zod 4 schemas; RFC 9457 problem details with JSON Pointer field errors that never echo the submitted value; safe request IDs; and `loadConfig`, which validates environment variables at startup and names bad variables without their values. |
| `src/express/app.ts` | `createExpressApp(config)` for Express 5.3: Helmet 8 headers; `trust proxy` as a hop count, never `true`; a per-address rate limit; bearer authentication before the JSON parser, so anonymous clients cannot make the server parse bodies; `express.json` with a 16 KiB limit, strict JSON, and `inflate: false`; 415 for other media types; a tenant-scoped 404; an `async` route whose rejections Express 5 forwards to the error handler; 504 and 502 for upstream failures; a problem-details 404; and a terminal error handler that logs the error and returns a bare 500. |
| `src/express/main.ts` | The entry point: loads the configuration, listens, reports not ready on `SIGTERM`, drains with `closeGracefully`, closes the store, and lets the process exit on its own. |
| `src/nest/` | The same API in NestJS 12.6: a global guard registered as `APP_GUARD` with a `@Public()` opt-out; zod schemas passed to `@Body({ schema })` and `@Query({ schema })` and checked by `StandardSchemaValidationPipe`; an exception filter for problem details; Nest middleware for 415; `app.enableCsrfProtection()`, `app.useSecurityHeaders()`, and `app.useBodyParser("json", …)` with the default parser turned off; `HttpDrain`, a `beforeApplicationShutdown` hook that drains the HTTP server before Nest closes it; and an `onApplicationShutdown` hook that closes the store. `main.ts` uses `app.enableShutdownHooks()`. |

## What the tests check

| Test file | Checks |
| --- | --- |
| `contract.test.ts` (40: 20 for each app) | Liveness is public; a walk over the Express router (Nest's routes included) finds every route and checks that each one outside the public list answers 401 without a token; 401 is a problem with a `Bearer` challenge for missing, wrong, non-Bearer, and malformed credentials; create returns 201, a `Location`, and only public fields; unknown fields (`tenantId`), strings, floats, booleans, and `null` for integers are rejected; validation errors and malformed-JSON errors do not echo the submitted value; a body over the limit is a 413 problem; `text/plain` and gzip-compressed bodies are 415; another tenant's project, a missing one, and a malformed ID give identical 404s; unknown routes are a 404 problem; CSP, `nosniff`, `SAMEORIGIN` framing, and HSTS are on successes and errors and `X-Powered-By` is not; a safe inbound request ID is reused and anything else is replaced; the budget query is strict; a good upstream answer is converted; an upstream that never answers is a 504 after the 300 ms deadline and the outbound call is cancelled; upstream 500s, a payload that breaks the contract, a redirect (which would have succeeded if followed), and a 100 KB body are 502s, logged, and not quoted to the client; a client that disconnects cancels the upstream call and nothing is logged as an error; and sync and async failures are a bare 500 whose detail is only in the log. |
| `express.test.ts` (6) | With no trusted proxy, changing `X-Forwarded-For` does not dodge the rate limit; with `trust proxy` set to `true`, it does (the anti-pattern); with one trusted hop, the address the proxy appended is used; readiness follows the process state and liveness does not; Express 5 sends a rejected `async` handler to the error handler; without a terminal handler, Express in development mode sends the error message and stack to the client. |
| `nest.test.ts` (6) | Cross-site and same-site `POST`s are refused with a 403 problem before the handler runs; same-origin, user-initiated (`none`), and non-browser requests are allowed; without Fetch Metadata, `Origin` must match `Host`; safe methods are not checked; the server Nest creates gets the explicit limits; during `app.close()` an in-flight request finishes with `Connection: close`, new connections are refused, and the store closes after the HTTP drain. |
| `server.test.ts` (11) | The production limits are set explicitly; a slowloris client gets 408 and is disconnected; a connection that sends nothing is closed by the header timeout; a slow body is cut off by the request timeout; oversized headers get 431; an idle keep-alive connection is closed; shutdown finishes in-flight requests with `Connection: close` without waiting for keep-alive timeouts and then refuses connections; neither a response that was already streaming when shutdown started nor a never-used connection holds shutdown; on Node.js 22 and 24, `server.close()` alone waits on a never-used connection, because it also stops the header-timeout checks (the anti-pattern), while on Node.js 26 it does not; and requests still running after the grace period are cut off. |
| `process.test.ts` (4) | Each entry point, started as a child process, finishes an in-flight request after `SIGTERM` and exits (Express with code 0 once nothing is left running; Nest by re-raising the signal after its hooks), and exits with code 1 on invalid configuration, naming the variable but not its value. |
| `units.test.ts` (14) | Token parsing; configuration defaults, the loopback-only `http` rule, ranges, and error messages; JSON Pointer escaping; the 20-error cap; which errors keep their status; the rate limiter's window, `Retry-After`, and memory bound; the store's capacity and refusal after closing; and that the body-parser Express resolves is 2.4.0 or newer. |

## Run it

Node.js 22.18 or newer (CI runs 22, 24, and 26).

```bash
cd examples/node-web
npm ci
npm test          # compiles with tsc to dist/, then runs node --test
```

The code is compiled rather than run with Node's type stripping because NestJS needs `experimentalDecorators` and `emitDecoratorMetadata`, which are not erasable syntax.

## Recorded result

On 2026-12-07 in a Linux container, 81 tests passed on Node.js 22.23.5 with TypeScript 7.0.2 (`tsc` compiled the legacy decorators and their metadata). Versions: Express 5.3.0 (with body-parser 2.4.0), NestJS 12.6.3, Helmet 8.3.0, zod 4.6.7, reflect-metadata 0.2.2, rxjs 7.8.2.

Ninety-two deliberate bugs were each run against the tests. The first full run caught 87. The five it missed led to new or stronger tests: a store with no capacity limit, an outbound client that followed redirects (the first redirect test pointed at an address that failed anyway), a client disconnect reported as an upstream error, shutdown that waited on a response already streaming when it started, and the Express entry point not closing the store. Eight further bugs had only been caught because they no longer compiled, and were rewritten so they did; all 13 were then caught. The bugs covered token parsing and lookup, JSON Pointer escaping, error caps and exposure, tenant scoping, public fields, strict and coercing schemas, the redirect, size, deadline, and cancellation rules of the outbound client, request IDs, configuration rules and messages, each server limit and each shutdown step, Helmet, `trust proxy`, body limits, inflation, media types, the 401 challenge, the 404 and error handlers, logging, readiness, the rate limiter's window, eviction, and key, and in NestJS the global guard, filter, and pipe, the `@Public()` metadata, CSRF protection, security headers, the body parser, server limits, connection tracking, the HTTP drain, and shutdown hooks.

## Limits

- Only HTTP/1.1 over plain TCP on loopback is exercised. TLS, HTTP/2, a real reverse proxy, and a load balancer's idle timeout are not.
- The rate limiter is per process and in memory; production limits belong in a shared store or at the edge.
- Tokens are fixed digests to keep the example small; the [authentication standard](../../06-security/authentication.md) covers OpenID Connect and sessions. The CSRF tests use a bearer token only to reach the handler; CSRF matters when a browser sends cookies.
- The store stands in for a database pool; no database driver, ORM, or migrations are used.
- The Node.js 24 and 26 results come from CI, not from this container.
- The timing tests use deadlines of 0.3 to 0.6 seconds with generous upper bounds; they passed repeatedly here, but a heavily loaded machine could make them slower.
