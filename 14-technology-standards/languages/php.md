---
id: technology.language.php
status: draft
owner: PHP Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# PHP

## Version context

- Status on 2026-12-07 (php.net/supported-versions): **PHP 8.6** (released 2026-11-19; active support to 2028-12-31, security fixes to 2030-12-31) and **PHP 8.5** (active to 2027-12-31) are in active support. **8.4** is in active support until 2026-12-31, then security-only until 2028-12-31. **8.3** is security-only until 2027-12-31. **8.2** reaches end of life on **2026-12-31**; move off it now. 8.1 and older are unsupported.
- Use a version in active support for new work (8.5 or 8.6 once your dependencies support it). Declare the range in `composer.json` (`"php": ">=8.3"` in the example) and test both the lowest and the newest version you claim; CI runs the example on 8.3 and 8.6.
- Tested versions: PHP 8.3.6 locally, with PHPUnit 12.5.47 and PHPStan 2.4.0 at level `max`; CI adds PHP 8.6 (see [language examples](../../examples/languages/README.md)).

## Recommended architecture and structure

- A Composer project with PSR-4 autoloading (`src/` and `tests/`), one class per file, and `declare(strict_types=1);` at the top of every file. Without strict types, `"5 apples"` passed to an `int` parameter is coerced or warned about instead of rejected.
- Keep domain logic in plain classes (`final readonly class` for values) that do not depend on the framework, superglobals, or the request; adapters translate HTTP, CLI, and queue input into those types. Framework rules are in the [Laravel guide](../backend/laravel.md).
- Long-running workers (queues, Swoole, FrankenPHP, RoadRunner) keep state between requests: no static caches of request data, and reset services between jobs.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Set request size limits in the web server and PHP (`post_max_size`, `upload_max_filesize`), and timeouts on every outbound call (cURL `CURLOPT_TIMEOUT`, Guzzle `timeout` and `connect_timeout`).

## Conventions

- Follow PER Coding Style (the successor to PSR-12) through a formatter (PHP-CS-Fixer or PHP_CodeSniffer) in CI. Run PHPStan or Psalm at the highest level you can sustain; the example runs PHPStan at `max` on `src` and `tests`. Type everything: parameters, returns, properties, and generics through PHPDoc (`list<FieldError>`, `array<string, mixed>`).
- Compare with `===`. Loose comparison has rules most readers cannot predict, and `in_array`, `array_search`, and `switch` use it unless told otherwise (pass `true` as the strict argument; prefer `match`).
- Decode JSON with `json_decode($json, false, 512, JSON_THROW_ON_ERROR)`. With associative decoding (`true`), `{}` and `[]` both become `array()`, so "not an object" cannot be detected; a test in the example shows this. With object decoding, objects arrive as `stdClass` and lists as arrays.
- Strings are byte strings. `strlen` counts bytes; use `mb_strlen($s, 'UTF-8')` for user-visible limits. `trim()` strips only ASCII whitespace; the example trims with `preg_replace('/^[\s]+|[\s]+$/u', ...)` and a test shows `trim()` leaving a no-break space. Use the `u` modifier on every regular expression applied to user text, and check `preg_*` return values (`false` or `null` means an error such as invalid UTF-8).
- Throw exceptions for failures, not `false` returns, and convert warnings to exceptions in your error handler. Use enums (8.1+) and `readonly` properties for closed sets and values.

## Dependencies and security

- Commit `composer.lock`, install with `composer install --no-dev` for production, and run `composer audit` in CI. Pin the Composer version in CI. Review packages that run Composer plugins (`allow-plugins` is empty in the example).
- Use PDO with prepared statements and `PDO::ATTR_EMULATE_PREPARES => false` where the driver supports it, and set `PDO::ERRMODE_EXCEPTION` ([database baseline](../../05-databases/database-baseline.md)). Never build SQL, shell commands (`exec`, `system`, backticks), or file paths from user input; use `escapeshellarg` only when a shell is unavoidable.
- Never call `unserialize()` on untrusted data (object injection); use JSON. Never `include` or `require` a path derived from input. Escape output for its context (`htmlspecialchars($s, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8')` or the template engine's auto-escaping).
- Hash passwords with `password_hash` (`PASSWORD_ARGON2ID` or the default bcrypt) and check with `password_verify`; use `random_bytes` for tokens and `hash_equals` for comparisons. Regenerate the session id on login and set `session.cookie_secure`, `cookie_httponly`, and `cookie_samesite`.
- Production `php.ini`: `display_errors=Off`, `log_errors=On`, `expose_php=Off`, and `allow_url_include=Off`.

## Testing and performance

- PHPUnit 12 (requires PHP 8.3) with attributes (`#[DataProvider]`) and strict settings in `phpunit.xml` (`failOnWarning`, `failOnRisky`, `beStrictAboutOutputDuringTests`). The example runs all 28 shared vectors through one data provider.
- Write tests that can fail: replacing `mb_strlen` with `strlen` failed the emoji vectors, and accepting PHP arrays as objects failed tests and was also flagged by PHPStan. Infection automates mutation testing for PHP.
- Enable OPcache in production (with `opcache.validate_timestamps=0` for immutable deployments) and consider the JIT only after measuring. Profile with Xdebug or Blackfire in non-production; avoid N+1 queries; cache with care in long-running workers.

## Deployment and anti-patterns

- Build an immutable image with `composer install --no-dev --classmap-authoritative`, OPcache enabled, and PHP-FPM or a long-running server as a non-root user. Keep secrets in the environment or a secret store, not in `.env` files baked into the image.
- Anti-patterns: missing `strict_types`; `==` comparisons on user input; associative `json_decode` when the object-or-list distinction matters; `strlen` and `trim` on Unicode text; `unserialize` on input; string-built SQL; `@` error suppression; `display_errors=On` in production; static request state in long-running workers; unpinned dependencies.

## Production readiness

- [ ] Supported PHP version (active support for new work) declared in `composer.json` and tested in CI; `composer.lock` committed; `composer audit` clean.
- [ ] `strict_types` everywhere; static analysis at a high level and tests pass in CI.
- [ ] Prepared statements only; no `unserialize`, `eval`, or dynamic `include` on input; output escaped.
- [ ] Production `php.ini` hardened; OPcache on; sessions and cookies configured securely.
- [ ] Image built with `--no-dev`, runs as non-root, and has health checks and structured logs.

## Implementation example

```php
<?php

declare(strict_types=1);

$input = json_decode($body, false, 512, JSON_THROW_ON_ERROR); // objects stay stdClass, so {} and [] differ
if (!$input instanceof \stdClass) {
    return [new FieldError('$', 'not_object')];
}
$name = preg_replace('/^[\s]+|[\s]+$/u', '', $raw) ?? ''; // trim() would keep U+00A0
if (mb_strlen($name, 'UTF-8') > 80) {                      // strlen() would count bytes
    $errors[] = new FieldError('displayName', 'too_long');
}
```

The parser is in [`examples/languages/php`](../../examples/languages/README.md): 31 tests pass and PHPStan level `max` reports no errors on PHP 8.3.

## References

- [PHP supported versions](https://www.php.net/supported-versions.php); checked 2026-12-07.
- [PHP manual: strict typing](https://www.php.net/manual/en/language.types.declarations.php#language.types.declarations.strict), [json_decode](https://www.php.net/manual/en/function.json-decode.php), and [mb_strlen](https://www.php.net/manual/en/function.mb-strlen.php).
- [PER Coding Style](https://www.php-fig.org/per/coding-style/) and [PSR-4](https://www.php-fig.org/psr/psr-4/).
- [OWASP PHP Configuration Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/PHP_Configuration_Cheat_Sheet.html) and [Deserialization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html).
- [PHPUnit 12 documentation](https://docs.phpunit.de/en/12.5/) and [PHPStan rule levels](https://phpstan.org/user-guide/rule-levels).
- [Composer: audit](https://getcomposer.org/doc/03-cli.md#audit).
- Packagist data for PHPUnit and PHPStan, read 2026-12-07.
- Executable evidence: [language examples](../../examples/languages/README.md).

## Last reviewed

2026-12-07
