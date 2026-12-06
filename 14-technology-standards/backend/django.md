---
id: technology.backend.django
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# Django

## Version context

Choose a currently supported Django release and matching Python/database versions. Django 6.1 was the latest release series listed on 2026-12-06; the official download page also lists supported 6.0 and 5.2 LTS series. Verify the support matrix and upgrade guide before pinning or upgrading.

## Architecture and structure

Use Django apps for cohesive domain capabilities. Keep views thin and business invariants in explicit service/domain functions or model behavior appropriate to the project. Treat admin access and management commands as privileged interfaces.

## Conventions and dependencies

Use migrations, settings separation, named URL routes, and framework conventions. Pin dependencies. Avoid import-time database or network work. Keep production secrets/config outside settings committed to source.

## Security and testing

Use built-in CSRF, password, session, and template protections correctly; do not disable middleware to solve integration errors. Enforce object-level permissions, validate uploads, and review ALLOWED_HOSTS, HTTPS, cookies, and debug settings. Test migrations, permissions, forms, and multi-tenant boundaries.

## Performance and deployment

Inspect ORM queries and prefetch/select related only for measured paths. Configure database pools and cache/session ownership intentionally. Deploy under supported WSGI/ASGI servers with static collection, health checks, non-root identity, and graceful worker draining.

## Anti-patterns and production readiness

Avoid giant models/views, raw SQL string concatenation, unbounded admin permissions, DEBUG in production, and schema changes incompatible with rolling releases.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Use `transaction.atomic()` around one application invariant and handle commit-time failures. Async views do not make synchronous ORM or middleware work non-blocking; use only async-safe APIs on an ASGI path and follow Django's async-safety checks. Treat admin and management commands as independent privileged entry points.

## References

- Django documentation: https://docs.djangoproject.com/
- Django security: https://docs.djangoproject.com/en/stable/topics/security/
- Django supported versions: https://www.djangoproject.com/download/
- Django download/support matrix, checked 2026-12-06: https://www.djangoproject.com/download/
- Django asynchronous support: https://docs.djangoproject.com/en/stable/topics/async/

## Last reviewed

2026-12-06
