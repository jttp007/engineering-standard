---
id: technology.backend.laravel
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-08
next_review: 2027-06-08
---
# Laravel

## Version context

Checked 2026-12-08:

- **Supported releases.** Laravel 13 (released 17 March 2026) needs PHP 8.3 to 8.5; it receives bug fixes until the third quarter of 2027 and security fixes until 17 March 2028. Laravel 12's security fixes end on 24 February 2027, so plan its upgrade now. Laravel 14 is expected in the first quarter of 2027 and is expected to need PHP 8.4. Do not assume a PHP release Laravel does not list.
- **Laravel 13 changes that matter to APIs:** the `PreventRequestForgery` middleware replaces token-only CSRF checks with origin-aware ones for browser routes; more behaviour is declared with PHP attributes (`#[Middleware]`, `#[Authorize]`); JSON:API resources are built in; and an AI SDK ships with the framework. Since Laravel 12, `HasUuids` generates UUIDv7 and the `local` disk is served at `/storage/{path}` (GET, and PUT for uploads) unless `serve` is false.
- Keep `composer.lock` in source, install with `composer install`, and run `composer audit` in CI. Track PHP security releases too: the PHP binary is part of the deployment.
- The tested example is [`examples/laravel`](../../examples/laravel/README.md): Laravel 13.45.0 with SQLite, 149 test cases run on PHP 8.3.6 here. CI runs PHP 8.3 and 8.5.

## Recommended architecture and structure

- Use the framework's structure: routes, thin controllers, middleware, models, providers, and jobs. Put rules that are not about HTTP in plain classes the controllers call, and keep them free of facades where they are tested on their own.
- Configure the application in `bootstrap/app.php`: routing, middleware groups, and exception rendering in one place. Remove what an API does not use (the `/api` prefix if it is the whole application, the web group, the storage routes).
- Define the public routes explicitly and give every other route the authentication middleware through its group, so a new route is protected unless someone removes the middleware on purpose.
- Read environment variables only in `config/*.php`, validate the values at boot in a service provider, and read `config()` elsewhere so `config:cache` works.

## Conventions and dependencies

- PHPUnit (or Pest) with `failOnWarning`, `failOnRisky`, and `failOnDeprecation`; Larastan or PHPStan at a level the team keeps; Laravel Pint for formatting.
- Add packages explicitly rather than relying on the framework's own dependencies (the example requires `brick/math` itself although Laravel already installs it).
- Log JSON to stderr in containers (`LOG_CHANNEL=stderr`, `LOG_STDERR_FORMATTER=Monolog\Formatter\JsonFormatter`). Put the request ID in Laravel's `Context`, which adds it to the `extra` of every log record; log the route (`$request->route()->uri()`), never the URL with its query.
- Validation and configuration messages name fields and variables, never their values.
- Add `/D` to regular expressions that end in `$`: without it, `$` also matches before a trailing newline, so `/^[A-Z]{3}$/` accepts `"EUR\n"`.

## Security requirements

- **Request bodies.** `$request->json()` and `$request->all()` turn malformed JSON into an empty array without an error, keep the last of duplicate names, and turn a body of `"x"` into `[0 => "x"]`; the example's tests show each. Validation then reports "required" for a body that was never parsed. For a strict contract, check the media type exactly, refuse `Content-Encoding`, compare the length with your limit, decode `getContent()` yourself with `JSON_THROW_ON_ERROR`, a depth, and `JSON_BIGINT_AS_STRING`, and reject duplicate names.
- **Validation rules.** The `integer` rule accepts `"5"`, `" 5"`, and `true`; use `integer:strict` (and `string`, `boolean:strict`, `numeric:strict`) for JSON. `validated()` silently drops fields you did not list; list unknown fields as errors when the contract is closed.
- **Mass assignment.** Give every model `$fillable` and set ownership fields (`tenant_id`, `created_by`) in code. Call `Model::shouldBeStrict()` so filling an unlisted attribute throws instead of being dropped silently, and lazy loading and missing attributes fail loudly.
- **Authorization.** Implicit route-model binding finds a record by key alone; the example's test shows it returning another tenant's project. Look records up through a tenant-scoped query (or a scoped binding), return identical 404s, and check existence before validating the rest of the request. Use policies or gates for object decisions, per the [authorization standard](../../06-security/authorization.md).
- **Query strings.** PHP keeps the last of repeated parameters (`?currency=EUR&currency=GBP` gives `GBP`) and turns `currency[]=` into an array. Where repetition matters, parse `QUERY_STRING` yourself.
- **Errors.** With `APP_DEBUG=true` the default JSON error contains the exception message and trace. Register one renderer in `withExceptions` that returns problem details for every exception regardless of debug mode, passes on only the headers you choose (`Allow`, `Retry-After`), and returns an `HttpResponseException`'s own response: a render-everything callback that ignores it turns framework responses, such as a rate limiter's custom 429, into 500s. A failure while the application boots happens before any middleware, so that 500 has no security headers; turn `expose_php` off in `php.ini` rather than relying on middleware to remove `X-Powered-By`.
- **Body size and slow clients.** PHP reads the whole request body before the application runs; the example's test shows a client that declares more than it sends holding a worker. Bound bodies and slow clients in the web server (`client_max_body_size`, `client_body_timeout` in nginx) and `post_max_size`, and check the length again in the application.
- **Outbound calls.** The `Http` client waits 30 seconds (10 to connect), follows up to five redirects, and returns a 500 without throwing. Set `timeout()` (a total for the whole transfer with the cURL handler) and `connectTimeout()`, call `withoutRedirecting()`, send no `Accept-Encoding` and set `decode_content` off, stop large transfers with a `progress` callback, accept only the statuses you expect, and validate path segments. Use `Http::fake()` with `preventStrayRequests()` for tests of callers, and a real local server for tests of the client itself.
- **CSRF, cookies, and sessions.** Token-authenticated API routes need no session or CSRF middleware; keep them out of the `web` group so no cookie is set. Browser routes keep `PreventRequestForgery`.
- **Rate limiting.** `RateLimiter::for()` keyed by tenant or user, after authentication so anonymous requests cannot use a tenant's quota, on a shared cache store (Redis) when there is more than one instance.

## Testing strategy

- Feature tests through the HTTP kernel with raw bodies (`$this->call()` with content and server variables) so malformed and duplicate JSON reach the application as clients send them.
- Test the outbound client against a real local server (`php -S` with `PHP_CLI_SERVER_WORKERS`) to exercise timeouts, redirects, size caps, and compression; fakes cannot.
- Capture logs with a Monolog `TestHandler` channel and assert levels, messages, and the request ID in `extra`.
- Run the application behind `php -S` and through `artisan` as child processes with production settings to test configuration failures, headers PHP adds, and JSON logs.
- Test the anti-patterns (lenient JSON, the `integer` rule, PHP's query parsing, implicit binding, debug errors, the default `Http` client) so readers can see why the code is written as it is.
- Run the suite on the oldest and newest PHP releases you support.

## Performance considerations

- Find N+1 queries with `Model::preventLazyLoading()` (part of strict mode) and eager load deliberately; add indexes for every tenant-scoped lookup.
- Run `php artisan optimize` (config, route, event, and view caches) at build or deploy time, and enable OPcache with timestamp validation off in images.
- Size PHP-FPM `pm.max_children` from memory per worker, and database connections from workers times instances; long upstream calls hold a worker for their whole deadline.
- Move slow work to queues with timeouts, retries with backoff, and idempotent jobs.
- Consider Octane (FrankenPHP, Swoole, RoadRunner) only with tests for state that leaks between requests.

## Deployment standards

- Build immutable images or release directories with `composer install --no-dev --optimize-autoloader`, cached configuration, and `APP_DEBUG=false`; run as a non-root user.
- Run migrations as a separate, ordered step before the new release takes traffic, and write them to be compatible with the previous release.
- Readiness checks the database; liveness checks only the process.
- On shutdown, PHP-FPM finishes in-flight requests on `SIGQUIT` (`process_control_timeout` bounds it), and queue workers finish the current job on `SIGTERM` when `--timeout` and the platform's grace period allow it. Restart workers on deploy (`queue:restart`).
- Keep the web server's body and timeout limits, `post_max_size`, and the application's limit consistent, smallest first.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Use strict validators or Form Requests for transport input, policies or gates for object decisions, `DB::transaction()` for one use case, and unique-job and overlap constraints only where their cache or lock store is shared across instances. Define overlap and missed-run behaviour for scheduled work.

## Common anti-patterns

- `$request->all()` or `$request->json()` as the source of truth without checking that the body parsed.
- `integer`, `numeric`, and `boolean` rules without `:strict` on JSON input.
- `Model::create($request->all())`, empty `$guarded`, or ownership fields in `$fillable`.
- Implicit route-model binding without a tenant scope.
- `APP_DEBUG=true` outside a workstation, or an exception renderer that varies with it.
- `Http::get()` with default timeouts and redirects, and treating any response as success.
- Logging full URLs, request bodies, or tokens.
- Relying on PHP to bound request bodies, or on `post_max_size` alone.
- Serving `/storage/{path}` from an API that does not need it.
- Queue jobs without timeouts, retry limits, or idempotency.

## Production readiness checklist

- [ ] Laravel 13 on a supported PHP (8.3 to 8.5), `composer audit` clean, lockfile committed, CI on the oldest and newest PHP.
- [ ] Configuration validated at boot with messages that do not contain values; config cached; `APP_DEBUG=false`.
- [ ] Bodies: exact media type, no encodings, length checks in the web server and the application, strict JSON with duplicates refused, strict rules.
- [ ] Every non-public route authenticated through its group, tested by walking the route table; tenant-scoped lookups with identical 404s.
- [ ] One exception renderer producing problem details; request ID and security headers on errors; `expose_php` off.
- [ ] `Model::shouldBeStrict()`; `$fillable` on every model.
- [ ] Outbound clients: total timeout, no redirects, no decompression, size cap, status and shape checks.
- [ ] Per-tenant rate limits on a shared store; JSON logs with request IDs and route patterns.
- [ ] Unused framework routes (storage, health defaults) removed; workers drained on deploy.

## Implementation examples

From [`examples/laravel`](../../examples/laravel/README.md). Middleware and exception rendering in `bootstrap/app.php`:

```php
->withMiddleware(function (Middleware $middleware): void {
    $middleware->prepend([RequestId::class, SecurityHeaders::class, AccessLog::class]);
    $middleware->group('api', [AuthenticateToken::class, ThrottleRequests::using('api')]);
})
->withExceptions(function (Exceptions $exceptions): void {
    $exceptions->render(fn (Throwable $e, Request $request) => Problems::fromThrowable($e));
})
```

The outbound call:

```php
$response = $this->http->baseUrl($this->baseUrl)
    ->timeout($this->timeout)              // the whole transfer
    ->connectTimeout(min($this->timeout, 1.0))
    ->withoutRedirecting()
    ->accept('application/json')
    ->withOptions([
        'decode_content' => false,
        'progress' => static function (int|float $expected, int|float $received): void {
            if ($expected > self::MAX_RESPONSE_BYTES || $received > self::MAX_RESPONSE_BYTES) {
                throw new ResponseTooLarge;
            }
        },
    ])
    ->get('rates/'.$currency);               // $currency matched /^[A-Z]{3}$/D
```

## References

- [Laravel release notes and support policy](https://laravel.com/docs/13.x/releases) (checked 2026-12-08)
- [Laravel validation rules](https://laravel.com/docs/13.x/validation#available-validation-rules)
- [Eloquent: mass assignment and strictness](https://laravel.com/docs/13.x/eloquent#mass-assignment)
- [Laravel HTTP client](https://laravel.com/docs/13.x/http-client)
- [Laravel error handling](https://laravel.com/docs/13.x/errors)
- [PHP supported versions](https://www.php.net/supported-versions.php)
- [Laravel example](../../examples/laravel/README.md)

## Last reviewed

2026-12-08. Versions checked on that date; the example ran on PHP 8.3.6 with Laravel 13.45.0. Review again when Laravel 14 ships (expected in the first quarter of 2027) and before Laravel 12's security support ends on 24 February 2027.
