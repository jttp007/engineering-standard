---
id: technology.language.php
status: draft
owner: PHP Standards Maintainer
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# PHP

## Version context

Use a PHP branch receiving security support under the official release policy and declare the minimum version in Composer metadata. PHP 8.6 was the newest supported branch on 2026-12-06; PHP 8.2 security support was scheduled to end on 2026-12-31. Verify current branch support before each runtime selection or upgrade.

## Recommended architecture and structure

Use Composer autoloading and namespaces. Keep the web document root limited to public assets and the entry point. Separate domain rules from HTTP, persistence, and framework adapters where complexity justifies it.

## Conventions

Follow PSR-12 or the repository's established formatter. Use strict typing where practical, explicit return types on public methods, and value objects for important domain distinctions. Avoid global mutable state and implicit coercion at trust boundaries.

## Implementation example

Bind values rather than interpolating them into SQL.

    $statement = $pdo->prepare('SELECT id FROM users WHERE id = :id');
    $statement->execute(['id' => $userId]);
    $userId = $statement->fetchColumn();

## Dependencies and security

Commit composer.lock for applications and review transitive packages. Use PDO or framework parameter binding; never concatenate untrusted SQL. Escape output for its context, protect session cookies and CSRF, and disable production debug pages.

## Testing and performance

Use PHPUnit or the project runner; add integration tests for database transactions and authorization. Test under the production PHP version and extensions. Measure with profiling; configure OPcache and PHP-FPM process limits from workload and memory budgets.

## Deployment and anti-patterns

Deploy immutable code, explicit extensions/configuration, non-root processes, health checks, and graceful worker draining. Avoid runtime dependency installation, writable code directories, unserialize on untrusted data, and shared session state without an explicit design.

## Production readiness

- [ ] Supported runtime, extensions, and Composer lock are reproducible
- [ ] Public root and secrets are isolated
- [ ] Input, output, session, and SQL protections are verified
- [ ] PHP-FPM, OPcache, logging, and health are capacity-tested

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Treat each web request and long-lived worker as a separate lifecycle: do not retain principal, tenant, transaction, or mutable job state across jobs in a persistent worker. Validate decoded payloads and authorization before persistence or serialization.

## References

- PHP manual: https://www.php.net/manual/en/
- PHP supported versions: https://www.php.net/supported-versions.php
- PHP version support matrix checked 2026-12-06: https://www.php.net/supported-versions.php
- PHP-FIG PSR standards: https://www.php-fig.org/psr/

## Last reviewed

2026-12-06
