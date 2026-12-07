---
id: technology.backend.nestjs
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# NestJS

## Version context

Checked 2026-12-07:

- **NestJS 12** was released in October 2026; **12.6.3** is current. Its core packages ship as ES modules, and CommonJS applications keep working through Node.js's `require(esm)`, so NestJS 12 needs Node.js 20.19+ or 22.12+. Run it on a supported LTS line ([Node.js services](nodejs.md)).
- **Validation without class-validator.** Parameter decorators accept a `schema` option that takes any Standard Schema object (zod, Valibot, ArkType): `@Body({ schema })`, `@Query({ schema })`, `@Param("id", { schema })`. The built-in `StandardSchemaValidationPipe` reads that schema. Without the pipe, the schema is never checked.
- **Built-in CSRF protection and security headers (12.1).** `app.enableCsrfProtection()` rejects state-changing requests that the browser reports as cross-origin, using `Sec-Fetch-Site` with an `Origin`/`Host` fallback (the algorithm of Go's `CrossOriginProtection`). `app.useSecurityHeaders()` sends Helmet 8's default headers without the `helmet` package. Both work on the Express, Fastify, and Node adapters.
- **TypeScript.** The NestJS 12 upgrade installs TypeScript 6. The example compiles with TypeScript 7.0.2 (released 8 July 2026), which still supports `experimentalDecorators` and `emitDecoratorMetadata`; NestJS's dependency injection needs both. Node.js type stripping cannot run decorators, so NestJS code is always compiled.
- NestJS 12 also adds `@nestjs/observe`, an observability SDK; it is not covered here, and [observability](../../04-backend/observability.md) applies whichever SDK is used.
- The tested example is [`examples/node-web`](../../examples/node-web/README.md): the same API as the [Express](express.md) build, on NestJS 12.6.3 with the Express adapter, checked by the same contract tests (Node.js 22.23.5 here; 22, 24, and 26 in CI).

## Recommended architecture and structure

- Use modules for cohesive capabilities, not one module per class. Pass configuration in through a dynamic module (`AppModule.forRoot(config)`) and injection tokens, so tests build the app with test settings and providers never read `process.env`.
- Keep controllers thin: they map HTTP to calls on services or domain code and back. Domain code does not import `@nestjs/*`.
- Put each concern in the matching Nest feature, and remember the order they run in: middleware, guards, interceptors, pipes, the handler, then exception filters for anything thrown.
  - Identity and access checks go in guards; register the authentication guard globally with `APP_GUARD` and mark public routes with metadata (`@Public()`), so a new route is protected by default.
  - Input validation goes in pipes (`APP_PIPE` with `StandardSchemaValidationPipe`).
  - Error mapping goes in one global exception filter (`APP_FILTER`).
- Close process-wide resources in lifecycle hooks: `onModuleDestroy`, `beforeApplicationShutdown`, and `onApplicationShutdown` run in that order around closing the HTTP server.

## Conventions and dependencies

- Pin `@nestjs/common`, `@nestjs/core`, the platform adapter, `reflect-metadata`, `rxjs`, and TypeScript together, and upgrade them together.
- Inject interfaces and configuration through tokens (`@Inject(APP_CONFIG)`); type-only imports disappear at runtime and leave no metadata to inject. With `verbatimModuleSyntax`, import injected classes as values.
- Create applications with `abortOnError: false` so a bootstrap failure throws instead of exiting the process, and `logger: false` in tests.
- Give `StandardSchemaValidationPipe` an `exceptionFactory` that returns your error format. The default answers 400 with messages of the form `path: message`.

## Security requirements

- **Deny by default.** A global guard with an explicit `@Public()` opt-out. The example walks the routes Nest registers on the Express instance and checks that each one outside a public list answers 401 without a token.
- **Validate every input.** Give every `@Body`, `@Query`, and `@Param` a schema, use strict object schemas so unknown fields are rejected, and register the validation pipe globally. Removing the `APP_PIPE` provider while keeping the `schema` options made the example's tests fail: the schemas were silently ignored.
- **CSRF.** Call `app.enableCsrfProtection()` whenever a browser can send credentials automatically (cookies). In the tests, `Sec-Fetch-Site: cross-site` and `same-site` `POST`s get 403 before the handler runs; `same-origin`, `none`, and requests without browser headers are allowed; without Fetch Metadata, an `Origin` that does not match `Host` gets 403. `GET`, `HEAD`, and `OPTIONS` are never checked, so they must not change state. `X-Forwarded-Host` is ignored: behind a proxy that rewrites `Host`, preserve it or list the public origin in `trustedOrigins`. Browsers send `Sec-Fetch-Site` only to HTTPS or `localhost` origins.
- **Security headers.** `app.useSecurityHeaders()` (or `helmet` on the Express adapter); the tests check the headers on successes and errors.
- **Body parsing.** Create the app with `bodyParser: false` and register the parser yourself: `app.useBodyParser("json", { limit, strict: true, inflate: false, type: "application/json" })`. By default, the Express adapter registers a JSON parser and an extended URL-encoded parser (nested objects) with body-parser's defaults: a 100 KB limit and decompression on. Errors from the parser (413, 400, 415) reach the exception filter.
- **Errors.** One `@Catch()` filter that returns problem details with fixed titles and never `exception.message`; log unexpected errors with the request ID. Keep error details out of `HttpException` messages anyway.
- **Tenant scoping.** Look objects up by tenant or owner and throw `NotFoundException` for others' objects, exactly as for missing ones.

## Testing strategy

- Start the real application with `app.listen(0)` and call it with `fetch`; the guard, pipes, filters, middleware, and body parser then all run as in production. The example runs the same contract tests against the NestJS and Express builds.
- Use `Test.createTestingModule()` to replace providers when testing services in isolation; it is not used in the example.
- Add structural tests: every route requires authentication unless listed as public, and validation errors never echo input.
- Test shutdown with `app.close()` while a request is in flight, and the entry point with a real `SIGTERM`.

## Performance considerations

- Providers are singletons by default. Request-scoped providers (`Scope.REQUEST`) are created for every request, and so is everything that injects them; use them only when needed, and never keep per-request identity in a singleton.
- Choose the Express or Fastify adapter from the middleware you need and measured throughput.
- Keep interceptors and guards cheap; they run on every matched request.

## Deployment standards

- Call `app.enableShutdownHooks()` so `SIGTERM` runs the shutdown sequence. By default Nest re-raises the signal when it finishes, so the process ends by signal (exit status 143 in a shell); pass `{ useProcessExit: true }` to exit with code 0.
- Nest's own close calls `server.close()`, which waits for idle keep-alive connections and, on Node.js 22 and 24, for connections that were opened but never used (in the tests on Node.js 22, a spare connection opened by `fetch` held `app.close()` for about 4 seconds). `forceCloseConnections: true` destroys in-flight requests too, and `return503OnClosing` answers new requests on open connections with a plain-text 503. The example instead drains in a `beforeApplicationShutdown` hook: idle and unused connections are closed, in-flight requests finish with `Connection: close`, and anything left after the grace period is destroyed.
- Apply explicit server limits to the server Nest creates (`app.getHttpServer()`), as in [Node.js services](nodejs.md). Two limits cannot be changed afterwards: `connectionsCheckingInterval` is fixed when a server is created, and `maxHeaderSize` can then only be set for the whole process with `--max-http-header-size`.
- Build once with `tsc` (or the Nest CLI), run the compiled output as a non-root user, and validate configuration before `NestFactory.create`.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Keep request parsing and validation in pipes, identity and operation checks in guards, response cross-cutting behaviour in interceptors, and error mapping in exception filters, and verify the order with integration tests.

## Common anti-patterns

- `@Body({ schema })` without a registered `StandardSchemaValidationPipe`.
- Guards added per controller instead of globally, so a new controller ships unprotected.
- Exception filters that return `exception.message` or the validation pipe's default messages to clients.
- The default body parsers in production (100 KB, decompression on, extended URL-encoded bodies), or `rawBody` turned on everywhere.
- Cookie-based sessions without `enableCsrfProtection()` or a token scheme.
- `forceCloseConnections: true` as the shutdown strategy, cutting in-flight requests.
- Services that read `process.env` directly, or keep request data in singleton fields.
- Large shared "common" modules that every feature imports.

## Production readiness checklist

- [ ] NestJS 12 packages, `reflect-metadata`, and TypeScript pinned together; Node.js 20.19+/22.12+ (an LTS line).
- [ ] Global authentication guard with `@Public()` opt-outs and a route-walk test.
- [ ] `StandardSchemaValidationPipe` registered as `APP_PIPE`; strict schemas on every parameter; custom error format.
- [ ] `useSecurityHeaders()` (or Helmet) and, for cookie authentication, `enableCsrfProtection()`.
- [ ] Default body parser off; JSON parser with a limit and without inflation.
- [ ] Global exception filter returning problem details without messages.
- [ ] `enableShutdownHooks()`, HTTP drained before providers close, and resources closed in `onApplicationShutdown`.
- [ ] Explicit server limits on the server Nest creates.

## Implementation examples

From [`examples/node-web/src/nest`](../../examples/node-web/README.md). The module registers the guard, filter, and validation pipe globally:

```typescript
providers: [
  { provide: APP_CONFIG, useValue: config },
  { provide: APP_GUARD, useClass: BearerAuthGuard },
  { provide: APP_FILTER, useClass: ProblemFilter },
  {
    provide: APP_PIPE,
    useValue: new StandardSchemaValidationPipe({
      exceptionFactory: (issues) => new SchemaValidationException(issues),
    }),
  },
  HttpDrain,
  StoreLifecycle,
],
```

The application turns on the 12.1 protections and its own body parser:

```typescript
const app = await NestFactory.create<NestExpressApplication>(AppModule.forRoot(config),
  new ExpressAdapter(), { bodyParser: false, logger: false, abortOnError: false });
app.useSecurityHeaders();
app.enableCsrfProtection();
app.useBodyParser("json", { limit: config.bodyLimitBytes, inflate: false, strict: true,
                            type: "application/json" });
```

A controller takes a zod schema directly:

```typescript
@Post()
@HttpCode(201)
create(@Body({ schema: createProjectSchema }) body: CreateProject,
       @CurrentIdentity() identity: Identity): ProjectView {
  return toView(this.store.create(identity, body));
}
```

## References

- [NestJS documentation](https://docs.nestjs.com/), [CSRF protection](https://docs.nestjs.com/security/csrf), and [security headers](https://docs.nestjs.com/security/helmet) (checked 2026-12-07)
- [InfoQ: NestJS 12 released](https://infoq.com/news/2026/10/nestjs-12-observability) (19 October 2026; checked 2026-12-07)
- [@nestjs/core 12.1.3 cross-origin protection source](https://app.unpkg.com/@nestjs/core@12.1.3/files/security/cross-origin-protection.d.ts) (checked 2026-12-07)
- [Announcing TypeScript 7.0](https://devblogs.microsoft.com/typescript/announcing-typescript-7-0/) (checked 2026-12-07)
- [Standard Schema](https://github.com/standard-schema/standard-schema)
- [Node.js web framework examples](../../examples/node-web/README.md)

## Last reviewed

2026-12-07. Versions and features checked on that date against the NestJS documentation and the installed 12.6.3 packages; the example ran on Node.js 22.23.5. Review again at each NestJS minor release.
