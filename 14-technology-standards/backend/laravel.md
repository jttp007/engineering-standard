---
id: technology.backend.laravel
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# Laravel

## Version context

Pin Laravel, PHP, Composer dependencies, and extensions. Laravel 13 was current on 2026-12-06 and its published compatibility matrix listed PHP 8.3–8.5; do not assume compatibility with PHP 8.6 until Laravel lists or verifies it. Check the official release notes and support policy for the selected major.

## Architecture and structure

Use framework conventions for routes, controllers, requests, policies, jobs, and events. Keep controllers focused and domain rules explicit. Use service classes only for cohesive behavior, not as a universal pass-through layer.

## Conventions and dependencies

Use Composer lockfile and documented framework upgrade paths. Validate requests with form requests or explicit validators. Use container injection, queues, and scheduled tasks with defined ownership and failure behavior.

## Security and testing

Use policies/gates for object authorization, CSRF protection for session forms, parameterized Eloquent/query builder operations, output escaping, rate limits, and signed webhook verification. Never rely on route hiding for authorization. Test policies, middleware, migrations, jobs, and validation.

## Performance and deployment

Measure queries, eager load where justified, and configure queue/database connections to capacity. Deploy immutable release directories or images, cache framework artifacts safely, run migrations in controlled order, and drain workers during release.

## Anti-patterns and production readiness

Avoid mass assignment without explicit allowlists, N+1 queries, synchronous long jobs in web requests, debug mode in production, and queue jobs without idempotency or retry limits.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Use Form Requests or validators for transport input, policies/gates for object decisions, `DB::transaction()` for a bounded use case, and queue middleware/unique job constraints only where their actual storage and deployment scope is understood. Define overlap and missed-run behavior for scheduled work.

## References

- Laravel documentation: https://laravel.com/docs
- Laravel release notes: https://laravel.com/docs/releases
- Laravel 13 release/support matrix checked 2026-12-06: https://laravel.com/docs/releases

## Last reviewed

2026-12-06
