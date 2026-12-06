---
id: technology.backend.aspnet-core
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# ASP.NET Core

## Version context

Pin ASP.NET Core, .NET target, and SDK. Use a supported .NET release and follow Microsoft's servicing lifecycle. On 2026-12-06, .NET 10 was the active LTS release and .NET 11 the active STS release; deploy the latest supported patch for the selected train.

## Architecture and structure

Use endpoint/controller boundaries, application/domain modules, and persistence adapters proportionately. Minimal APIs suit small, explicit endpoint surfaces; controllers and filters may fit established larger APIs. Keep authorization policy centralized and business rules explicit.

## Conventions and dependencies

Enable nullable references and analyzers. Use built-in DI with scoped lifetimes understood. Pin NuGet inputs and configure options binding/validation at startup. Pass cancellation tokens to I/O.

## Security and testing

Use ASP.NET Core authentication schemes and authorization policies; validate issuer, audience, signing keys, and claims as appropriate. Protect antiforgery for cookie flows, configure CORS narrowly, rate-limit exposed endpoints, and avoid trusting forwarded headers globally. Test auth, validation, persistence, and contract behavior.

## Performance and deployment

Bound Kestrel, thread pool, DB pools, and request bodies. Profile before micro-optimization. Deploy supported container or managed hosting with non-root identity, health checks, data protection key persistence, and graceful shutdown.

## Anti-patterns and production readiness

Avoid sync-over-async, singleton services holding request state, permissive CORS/auth defaults, unbounded hosted tasks, and secrets in appsettings committed to source.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Verify middleware order: exception handling early, then routing and the required authentication/authorization stages, then endpoints and any endpoint-specific rate limiting. Use options validation at startup, pass `HttpContext.RequestAborted`/cancellation tokens through I/O, and give hosted services bounded concurrency and shutdown behavior.

## References

- ASP.NET Core documentation: https://learn.microsoft.com/aspnet/core/
- .NET support policy: https://dotnet.microsoft.com/platform/support/policy/dotnet-core
- ASP.NET Core middleware order: https://learn.microsoft.com/aspnet/core/fundamentals/middleware (current-version guidance reviewed 2026-12-06)
- .NET supported releases checked 2026-12-06: https://dotnet.microsoft.com/platform/support/policy

## Last reviewed

2026-12-06
