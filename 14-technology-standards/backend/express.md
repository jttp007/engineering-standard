---
id: technology.backend.express
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Express

## Version context

Checked 2026-12-07:

- **Express 5.3.0** (9 October 2026) is current and needs Node.js 18 or newer; run it on a supported Node.js LTS line (see [Node.js services](nodejs.md)). Express 4 still receives security fixes, but new services should start on 5 and existing ones should plan the migration.
- **Express 5 changes that affect correctness and security:**
  - A rejected promise from an `async` handler or middleware goes to the error handler. In Express 4 it became an unhandled rejection, which ends the process on Node.js 15 and newer (or leaves the request open if something swallows it), unless every handler was wrapped.
  - `req.body` is `undefined` unless a parser ran (Express 4 initialised it to `{}`).
  - The default query parser is `"simple"` (Node's `querystring`), so `?a[b]=1` is no longer turned into nested objects; `req.query` is a read-only getter.
  - Routes use path-to-regexp 8: wildcards need a name (`/*splat`), and regular-expression characters in path strings are no longer supported.
  - `res.status()` accepts only integer codes from 100 to 999.
- **body-parser advisories** (Express 5 depends on body-parser 2):
  - CVE-2026-111181 (CVSS 7.5, published 23 October 2026): one compressed request with trailing bytes could crash any process using body-parser with default options, without authentication or a matching route. Fixed in body-parser 2.4.0 and 1.20.9; Express 5.3.0 installs 2.4.0.
  - CVE-2026-12590 (31 July 2026): an invalid `limit` value (an unparsable string or `NaN`) silently turned the size check off. Fixed in 2.3.0 and 1.20.6, which now throw when the parser is created.
  - Check the installed version with `npm ls body-parser`, because it is a transitive dependency.
- The tested example is [`examples/node-web`](../../examples/node-web/README.md) (Express 5.3.0, Helmet 8.3.0, zod 4.6.7; Node.js 22.23.5 here and 22, 24, and 26 in CI). The same contract tests also run against a [NestJS](nestjs.md) build of the API.

## Recommended architecture and structure

- Build the application in a factory, `createApp(config)`, that returns the Express app and does not listen. The entry point creates the HTTP server with explicit limits and owns shutdown ([Node.js services](nodejs.md)).
- Register middleware in a deliberate order and keep it in one place:
  1. request ID and access logging;
  2. security headers;
  3. public routes (liveness, readiness);
  4. rate limiting;
  5. authentication;
  6. body parsing;
  7. feature routers;
  8. a problem-details 404;
  9. the terminal error handler.

  Parsing after authentication means anonymous clients cannot make the server read and parse bodies.
- Group routes in `express.Router()` instances by feature. Put cross-cutting requirements (authentication, parsing) on the router so a new route inherits them.
- Keep business rules and data access out of handlers; handlers validate input, call a service, and map the result to HTTP.

## Conventions and dependencies

- Write handlers as `async` functions and let Express 5 forward rejections. Catch only the errors you turn into a specific response (for example an upstream timeout into 504).
- Validate `req.body`, `req.params`, and `req.query` with a schema (`safeParse`) in every handler; TypeScript types on `req` are not checks.
- The terminal error handler has four parameters, is registered last, and calls `next(err)` when `res.headersSent` is true so Express closes the connection.
- Pin Express, body-parser, and Helmet in the lock file; review the Express security releases page with each upgrade.

## Security requirements

- **Security headers.** Use Helmet 8 (`app.use(helmet())`): Content Security Policy, HSTS, `nosniff`, `SAMEORIGIN` framing, and no `X-Powered-By`. The example's tests check them on successful responses and on errors.
- **Proxies.** Set `trust proxy` to the number of proxies in front of the service (or their addresses), never `true`. With `true`, `req.ip` is the left-most `X-Forwarded-For` entry, which the client chooses: in the tests, a client rotating that header was never rate limited. With one trusted hop, the address the proxy appended is used and rotation does not help.
- **Request bodies.** `express.json({ limit, strict: true, inflate: false, type: "application/json" })` after authentication; answer 415 for other media types instead of validating an undefined body. Turn inflation back on only if clients must send compressed bodies, and then only with body-parser 2.4.0 or newer.
- **Authentication and authorization.** Authenticate on the router, deny by default, and test it: the example walks `app.router.stack` and checks that every route outside an explicit public list answers 401 without a token. Scope every lookup by tenant or owner and answer 404 for other tenants' objects. Follow the [authorization standard](../../06-security/authorization.md).
- **Errors.** Replace Express's default error handler. In development mode (when `NODE_ENV` is not `production`) it sends the error message and stack trace to the client; the example's test shows a connection string reaching the response. Return problem details with fixed titles and log the detail with the request ID.
- **Cross-site requests.** Express has no CSRF protection. An API that authenticates with bearer tokens is not exposed to CSRF; one that uses cookies needs `SameSite` cookies and an origin check (Fetch Metadata, as in [NestJS](nestjs.md)), or a token library such as `csrf-csrf`. Configure CORS with an explicit origin list. The example does not exercise cookies or CORS.
- Apply [API security](../../06-security/api-security.md) for rate limits and outbound calls.

## Testing strategy

- Start the app on a real server on port 0 and call it with `fetch`; no extra client library is needed. Use raw sockets for header-level behaviour.
- Test the middleware order indirectly: unauthenticated requests get 401 before any body is parsed, oversized bodies get 413, wrong media types 415, unknown routes a problem-details 404.
- Add the route walk so new routes are checked for authentication automatically.
- Test the proxy setting with forged `X-Forwarded-For` values, and the error handler with both synchronous and `async` failures.

## Performance considerations

- Keep middleware that does I/O off routes that do not need it; every `app.use` runs for every request it matches.
- Leave response compression to the reverse proxy or CDN where possible, and keep CPU-heavy work out of handlers.
- A per-process rate limiter only protects one process; enforce shared limits at the edge or in a shared store.

## Deployment standards

- Run behind a reverse proxy that terminates TLS, set `trust proxy` to match it, and set `NODE_ENV=production`.
- Use the Node.js server limits and graceful shutdown from [Node.js services](nodejs.md); `app.listen()` creates a server with default limits.
- Expose liveness and readiness routes before authentication.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Register request IDs, security headers, parsing limits, authentication, routing, and the terminal error handler in a deliberate order. The error handler belongs after the routes and must keep the response contract while logging a correlation ID.

## Common anti-patterns

- `app.set("trust proxy", true)` behind a single proxy.
- `express.json()` with default options before authentication, or a body limit read from configuration without validation.
- Relying on Express's default error handler, or sending `err.message` to clients.
- Express 4-era `asyncHandler` wrappers kept "just in case", hiding which version's behaviour the code relies on.
- Authorization checks repeated by hand in each handler instead of on the router.
- `app.listen()` in production without server limits or graceful shutdown.
- Treating TypeScript types on `req.body` as validation.

## Production readiness checklist

- [ ] Express 5 (or a supported 4.x with a migration plan); body-parser 2.4.0 or 1.20.9 or newer installed.
- [ ] Helmet registered; `X-Powered-By` absent.
- [ ] `trust proxy` set to the real hop count or addresses.
- [ ] Bodies parsed after authentication with a limit, strict JSON, and no unneeded inflation; 415 for other types.
- [ ] Authentication on routers and a route-walk test; tenant-scoped lookups with 404.
- [ ] Schema validation for bodies, params, and queries; problem details without echoed input.
- [ ] Terminal error handler registered last; `NODE_ENV=production`.
- [ ] Server limits and graceful shutdown from the Node.js guide.

## Implementation examples

From [`examples/node-web/src/express/app.ts`](../../examples/node-web/README.md):

```typescript
const app = express();
app.set("trust proxy", config.trustedProxyHops === 0 ? false : config.trustedProxyHops);
app.use(requestLogging(config.log));
app.use(helmet());
app.get("/health/live", (_req, res) => { res.json({ status: "ok" }); });

const api = express.Router();
api.use(rateLimitByIp(config.rateLimit));
api.use(requireBearer(config.tokens));
api.use(express.json({ limit: config.bodyLimitBytes, inflate: false, strict: true,
                       type: "application/json" }));
api.post("/projects", requireJson, (req, res) => {
  const parsed = createProjectSchema.safeParse(req.body);
  if (!parsed.success) { sendProblem(res, 422, issuesToErrors(parsed.error.issues)); return; }
  const project = config.store.create(identityOf(res), parsed.data);
  res.status(201).location(`/projects/${project.id}`).json(toView(project));
});
app.use(api);
app.use((_req, res) => { sendProblem(res, 404); });
app.use(problemHandler(config.log));
```

The tests also show the 4.x-to-5 difference that matters most: a route that throws after an `await` returns a 500 through the error handler instead of becoming an unhandled rejection.

## References

- [Express documentation](https://expressjs.com/) and [migrating to Express 5](https://expressjs.com/en/guide/migrating-5.html) (reviewed 2026-12-07)
- [Express 5.3.0 on npm](https://socket.dev/npm/package/express/overview/5.3.0) (checked 2026-12-07)
- [Express security release of 31 July 2026](https://expressjs.com/it/blog/2026-07-31-security-releases) and [CVE-2026-111181](https://advisories.gitlab.com/npm/body-parser/CVE-2026-111181/) (checked 2026-12-07)
- [Express security best practices](https://expressjs.com/en/advanced/best-practice-security.html) and [performance best practices](https://expressjs.com/en/advanced/best-practice-performance.html) (reviewed 2026-12-06)
- [Node.js web framework examples](../../examples/node-web/README.md)

## Last reviewed

2026-12-07. Versions and advisories checked on that date; the example ran on Node.js 22.23.5. Review again at each Express minor release and each body-parser advisory.
