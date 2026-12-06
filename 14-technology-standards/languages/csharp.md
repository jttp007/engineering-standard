---
id: technology.language.csharp
status: draft
owner: .NET Standards Maintainer
last_reviewed: 2026-12-06
next_review: 2027-06-06
---
# C#

## Version context

Pin the .NET SDK and target framework; check Microsoft's current support lifecycle and servicing policy before upgrades. On 2026-12-06, .NET 10 was the active LTS release and .NET 11 the active STS release; deploy the latest supported patch for the selected train.

## Recommended architecture and structure

Use solution and project boundaries that reflect deployable units and domain ownership. Keep ASP.NET Core, persistence, and external I/O at adapters when this improves testability. Avoid creating a project per namespace.

## Conventions

Enable nullable reference types for new or migrated code. Use async APIs end to end for I/O and pass CancellationToken through request-scoped operations. Dispose I/O and disposable services deterministically. Avoid async void outside event handlers.

## Implementation example

Pass cancellation into I/O and bind query values through a parameter. The parameter API below is provider-neutral ADO.NET shape; verify provider-specific behavior.

    await using var command = connection.CreateCommand();
    command.CommandText = "SELECT Id FROM Users WHERE Id = @id";
    var parameter = command.CreateParameter();
    parameter.ParameterName = "@id";
    parameter.Value = userId;
    command.Parameters.Add(parameter);
    await using var reader = await command.ExecuteReaderAsync(cancellationToken);

## Dependencies and security

Use NuGet with lock/central package management where appropriate; review transitive packages and advisories. Configure authentication and authorization policies explicitly. Protect data protection keys, secrets, cookies, antiforgery, and output encoding.

## Testing and performance

Use xUnit/NUnit/MSTest per repository, plus integration tests with real infrastructure behavior where feasible. Test authorization policies and cancellation. Profile allocations, GC, thread pool, and query performance before tuning.

## Deployment and anti-patterns

Deploy a framework-dependent or self-contained artifact intentionally. Set container-aware memory and CPU limits, readiness, health checks, and graceful shutdown. Avoid sync-over-async, service locator patterns, broad exception filters, and unbounded background tasks.

## Production readiness

- [ ] SDK/target framework and support policy are pinned
- [ ] Nullable analysis, analyzers, tests, and restore are reproducible
- [ ] Cancellation, disposal, and authorization paths are verified
- [ ] Deployment mode and health/shutdown behavior are documented

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Propagate `CancellationToken` through request-scoped I/O and background work, dispose connections/streams asynchronously when supported, validate options at startup, and avoid storing request or tenant state in singleton services.

## References

- .NET documentation: https://learn.microsoft.com/dotnet/
- .NET support policy: https://dotnet.microsoft.com/platform/support/policy/dotnet-core
- .NET supported releases checked 2026-12-06: https://dotnet.microsoft.com/platform/support/policy

## Last reviewed

2026-12-06
