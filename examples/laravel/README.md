# Laravel example

Executable evidence for the [Laravel](../../14-technology-standards/backend/laravel.md) guide. A small API (tenant-scoped projects with an exchange-rate lookup) on Laravel 13 with SQLite, Eloquent, the `Http` client, and the rate limiter. The only package added to the framework is `brick/math`, for decimal arithmetic. Most tests send requests through the application's HTTP kernel. The outbound client is tested against a real local server (`php -S` with several workers), and two tests run the application behind `php -S` and through `artisan` as child processes with production settings. A few tests show a framework or PHP default doing the wrong thing. Nothing needs a network.

## What it contains

| File | What it does |
| --- | --- |
| `bootstrap/app.php` | Request IDs, security headers, and the access log are prepended to the global middleware, so they see every response, errors included. The `api` group is replaced by token authentication followed by the per-tenant rate limiter: deny by default, and anonymous requests do not use a tenant's quota. One exception renderer turns everything into problem details whatever `APP_DEBUG` says. Routes have no `/api` prefix. |
| `routes/api.php` | The only public routes are `/livez` and `/readyz`, which remove the authentication and throttle middleware explicitly. |
| `app/Http/Controllers/ProjectController.php` | Create: exactly `application/json` (parameters allowed) and no `Content-Encoding`, or 415; a declared or actual length over the limit is 413; `StrictJson` (400) and `CreateProjectInput` (422) before anything is stored; `tenant_id` and `created_by` are set from the token, never from input. Read and budget: a tenant-scoped lookup, so another tenant's project, a missing one, and a malformed ID give the same 404, which comes before the query is checked; upstream timeouts are 504 and other upstream failures 502, logged as warnings without quoting the upstream. |
| `app/Projects/StrictJson.php` | `json_decode` with `JSON_THROW_ON_ERROR`, a depth of 32, and `JSON_BIGINT_AS_STRING`, then a scan that compares each object's decoded member names, because `json_decode` keeps the last duplicate. |
| `app/Projects/CreateProjectInput.php`, `StrictQuery.php` | Unknown members are listed by name; `integer:strict` and `string` (the plain `integer` rule accepts `"5"` and `true`); names are trimmed before `required` and `max:100`. The budget query is parsed from the raw query string, because PHP keeps the last of repeated parameters and turns `currency[]=` into an array. |
| `app/Rates/RatesClient.php` | `Http` with a total timeout (connect, headers, and body), no redirects, no decompression, a progress callback that stops a transfer past 16 KiB, only a 200 as an answer, and a check of the rate's type and range. The rate is passed on as its shortest decimal text (`json_encode`), and `Amount` converts with `brick/math`, rounding half up. |
| `app/Http/Middleware/*` | `RequestId` adds the ID to Laravel's `Context`, which puts it in the `extra` of every log record; `SecurityHeaders` also removes PHP's `X-Powered-By`; `AccessLog` records the route (`/projects/{id}`), never the URL or query; `AuthenticateToken` reads one `Bearer` header and looks the token up by SHA-256 digest. |
| `app/Projects/Problems.php` | RFC 9457 problem details with fixed titles, a request ID, at most 20 field errors, and only `Allow`, `Retry-After`, and rate-limit headers passed on from framework exceptions. An `HttpResponseException` keeps its own response. |
| `app/Providers/AppServiceProvider.php`, `app/Projects/ProjectsConfig.php` | Configuration is checked at boot and the messages name the environment variable, never its value; `Model::shouldBeStrict()`; the `api` rate limiter keyed by tenant. |
| `config/filesystems.php` | Laravel 12 and later serve the `local` disk at `/storage/{path}` (GET, and PUT for uploads) unless `serve` is false; this API turns it off. |
| `routes/console.php` | `php artisan projects:token {tenant} {user}` prints a new token once and stores only its digest. |

## What the tests check

149 test cases.

| Test file | Checks |
| --- | --- |
| `tests/Feature/ContractTest.php` (20) | Probes are public; a walk over the route table checks that every route outside the public list has the token middleware and answers 401, while an unmatched path is a 404 before any route middleware runs; 401 is a problem with a `Bearer` challenge for missing, wrong, Basic, short, trailing-text, lower-case, and newline-terminated credentials; create returns 201, a UUIDv7 `Location`, only public fields, and the tenant from the token; `tenant_id`, `tenantId`, `NAME`, strings for integers, `[]`, and `null` are 422 and nothing is stored; errors never echo the input; malformed JSON, trailing data, duplicates, and invalid UTF-8 are 400; bodies over the limit are 413 whether declared, actual, or sent without a length, the limit is exact, and anonymous clients get 401 first; other media types and gzip are 415; identical 404s; 404 and 405 (with `Allow`) are problems; security headers and no cookies on successes and errors; the request-ID rule; the strict query, including repeated and array parameters; conversion in decimal (`100 × 1.005` is 101); a hung upstream is a 504 after the deadline; upstream 500s, redirects, bodies outside the contract, and oversized bodies are 502s logged as warnings and not quoted; the rate limit is per tenant and anonymous requests do not count against it; the access log records the route with the request ID and no secrets; readiness follows the database and liveness does not. |
| `tests/Feature/RatesClientTest.php` (34) | The path and headers (no `Accept-Encoding`); only three upper-case letters are sent, including `"EUR\n"`, which a regular expression without `/D` accepts; only a 200 is an answer; answers outside the contract; rates keep their decimal text; a size cap exact to the byte and an endless body stopped before the deadline; a gzip answer is not inflated; one deadline covers a hung server and a body that stops part-way; an unreachable upstream is an error, not a timeout; redirects are not followed. |
| `tests/Feature/DefaultsTest.php` (9) | The anti-patterns: `$request->json()` turns malformed JSON into an empty array and keeps the last duplicate; the `integer` rule accepts `"5"`, `" 5"`, and `true`; `validated()` drops unknown fields silently while `all()` keeps them; without strict mode a non-fillable `tenant_id` is dropped silently (the example throws); PHP keeps the last repeated query parameter, and `$` matches before a trailing newline without `/D`; the `Http` client waits 30 seconds (10 to connect), follows redirects, and returns a 500 without throwing; implicit route-model binding finds another tenant's project; with `APP_DEBUG` the default JSON error contains the message and trace (the example's does not); the framework's default `filesystems.php` serves the local disk. |
| `tests/Feature/FailureTest.php` (2) | A database error (the table is gone) with `APP_DEBUG` off and on, and `Accept: text/html`: a bare 500 problem with the request ID and security headers and no SQL or exception text; one error log entry with the exception and the request ID; the access log records 500. |
| `tests/Feature/ProcessTest.php` (2) | Behind `php -S` with production settings: a token from `artisan`, create and read over real HTTP, no `X-Powered-By`, and JSON log lines on stderr with the request ID and without the token; a client that declares a 100 000-byte body and sends two bytes gets nothing, because PHP waits for the whole body before the application runs. Invalid configuration makes `artisan` exit non-zero naming `PROJECTS_RATES_URL` and `PROJECTS_BODY_LIMIT` without their values; the web server answers a 500 problem without them, but without the security headers and with `X-Powered-By`, because the failure happens before any middleware. |
| `tests/Unit/*` (82) | `StrictJson` on malformed input, escaped duplicates, nesting, and large integers; `StrictQuery`; every configuration rule with messages that never contain the value; parsing boundaries (100 characters, including multibyte), required and blank fields, wrong types, unknown names; problem details, pointer escaping, the error cap, header filtering, and responses that pass through; decimal conversion, including a case where rounding the float product gives the wrong answer on PHP 8.3. |

## Run it

PHP 8.3 or newer with `pdo_sqlite` and `curl` (CI runs 8.3 and 8.5), and Composer.

```bash
cd examples/laravel
composer install
composer audit
php vendor/bin/phpunit
```

The suite takes about 5 seconds.

## Recorded result

On 2026-12-08 in a Linux container with PHP 8.3.6, Laravel 13.45.0, Guzzle 8.6.4, and PHPUnit 12.5.47, all 149 test cases passed; `composer audit` reported no advisories.

Eighty-six deliberate bugs were each run against the tests. The first run caught 78. It led to one fix in the application (a render-everything exception callback turned the rate limiter's `HttpResponseException` into a 500; it now keeps the response) and to stronger tests: strict mode checked before the test changes it, a second decimal case that a float implementation gets wrong on PHP 8.3 (exactly 694227999898.4995410, rounded up to …899 by `round()` on the float product; the `100 × 1.005` case happens to come out right on 8.3 because `round()` pre-rounds), an endless upstream body long enough that only the progress cap stops it in time, a body sent without a length, and an escaped duplicate name that had been written unescaped. One mutation turned out to change nothing and was replaced by a unit test, and two were dropped because they cannot be observed: marking array entries as expecting a name in the duplicate scan, and loosening the UUIDv7 pre-check (the database only holds UUIDv7 IDs). All 83 in the final run were caught. They covered middleware order and membership, the public routes, the storage routes, configuration checks and messages, strict models, the rate-limit key, problem details and headers, duplicate detection, depth, large integers, unknown members, strict types, trimming, length and range limits, error order, the query rules, rounding, each outbound-client rule, request IDs and log context, security headers, `X-Powered-By`, the access log, the bearer format and challenge, media types, encodings, both length checks, `Location`, tenant assignment and scoping, 404 before 422, 502 and 504, readiness, fillable attributes, and the public view.

## Limits

- `php -S` is a development server. Production runs PHP-FPM or FrankenPHP behind a web server that must bound bodies (`client_max_body_size`) and slow clients itself; those limits are not exercised here.
- Laravel's request lifecycle has no equivalent of a request-abort token: a client that goes away does not cancel the upstream call, so the client's deadline is what bounds it.
- The rate limiter uses the `array` cache store in the tests, which works for one process only. Production needs a shared store (Redis), which was not run.
- No queue workers, scheduled tasks, or Octane are exercised.
- Tokens are bearer digests in a table to keep the example small; Sanctum or an OpenID Connect provider is the usual choice, and the [authentication standard](../../06-security/authentication.md) covers sessions and CSRF.
- Only PHP 8.3.6 was run here; CI runs 8.3 and 8.5.
