---
id: technology.language.csharp
status: draft
owner: .NET Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# C# and .NET

## Version context

- Status on 2026-12-07 (dotnet.microsoft.com support policy): **.NET 10** is the current long-term-support (LTS) release (10.0.15, supported until 2028-11-14) and ships with C# 14. **.NET 11** is a standard-term-support (STS) release (11.0.0, released 2026-11-10, also supported until 2028-11-14). **.NET 8 and .NET 9 reached end of support on 2026-11-10**; services still on them no longer receive security fixes.
- Use .NET 10 for new services unless you plan to move to .NET 12 within its support window; STS releases now have 24 months of support, so either choice is defensible if the upgrade is planned. Pin the SDK in `global.json` (the example uses `"rollForward": "latestFeature"`) and the target framework in each project.
- Tested versions: .NET SDK 10.0.115 (runtime 10.0.15) with xunit.v3 4.0.4 on Microsoft.Testing.Platform (see [language examples](../../examples/languages/README.md)).

## Recommended architecture and structure

- One solution (the example uses the XML `.slnx` format) with small projects that mirror real boundaries: domain, application, infrastructure, host. Reference inward only; the domain project has no framework packages.
- Model values with `record` types and nullability, closed sets with enums or a small class hierarchy, and results as types rather than exceptions for expected failures (the example returns `ParseResult` with a value or a list of errors).
- Use the generic host and dependency injection at the edges; keep constructors cheap and services stateless where possible. Framework rules are in the [ASP.NET Core guide](../backend/aspnet-core.md).

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Pass a `CancellationToken` through every async call that does I/O, use `IHttpClientFactory` (or a long-lived `HttpClient`) with explicit timeouts and resilience handlers, and use `BackgroundService` for workers with graceful stop.

## Conventions

- Enable `<Nullable>enable</Nullable>`, `<TreatWarningsAsErrors>true</TreatWarningsAsErrors>`, `<AnalysisLevel>latest-recommended</AnalysisLevel>`, and `<EnforceCodeStyleInBuild>true</EnforceCodeStyleInBuild>`, with rules tuned in `.editorconfig`. The analyzers changed the example's design: CA1711 rejected a class named `BoundedStream` that was not a stream, so it became `BoundedReader`.
- Async all the way: never block with `.Result` or `.Wait()`, use `ConfigureAwait(false)` in libraries, and do not use `async void` except for event handlers. Dispose with `using` and `await using`.
- `string.Length` counts UTF-16 code units. Use `EnumerateRunes()` for user-visible limits and `Rune.GetUnicodeCategory` for control characters. Compare identifiers with `StringComparison.Ordinal` (or `OrdinalIgnoreCase`) explicitly; culture-sensitive defaults vary by machine. `InvariantGlobalization` (set in the example) makes that consistent but removes culture data, so do not set it in apps that format for users.
- Integer arithmetic is unchecked by default and wraps silently. The example's `ReadAtMostAsync` originally computed `max + 1`, which overflows at `int.MaxValue`; a test exposed it and the code now widens to `long` first. Use `checked` blocks or `Math` helpers where sizes come from input, and `decimal` for money.
- Catch specific exceptions; let `OperationCanceledException` propagate; use `ArgumentNullException.ThrowIfNull` and related guard helpers at public boundaries.

## Dependencies and security

- Use central package management (`Directory.Packages.props`) and lock files (`RestorePackagesWithLockFile` plus `dotnet restore --locked-mode` in CI). NuGet audit runs on restore; fail the build on vulnerable packages and run `dotnet list package --vulnerable --include-transitive` in CI (clean for the example).
- Parameterize every query: EF Core LINQ, `FromSql` with interpolation (which creates parameters), or Dapper parameters; never `FromSqlRaw` with concatenated input ([database baseline](../../05-databases/database-baseline.md)).
- `BinaryFormatter` was removed in .NET 9; do not reintroduce it through a compatibility package. Use `System.Text.Json` with typed models, and validate after deserializing: `JsonDocument` accepts duplicate property names by default, and `System.Text.Json` ignores unknown members unless you set `JsonUnmappedMemberHandling.Disallow`.
- Use `RandomNumberGenerator` for tokens, `CryptographicOperations.FixedTimeEquals` for comparisons, the Data Protection API for application secrets at rest, and user secrets or a vault, never `appsettings.json`, for credentials.
- Bound reads of untrusted streams (`ReadAtMostAsync` in the example) and request bodies (Kestrel `MaxRequestBodySize`); a test feeds an endless stream and checks at most 4,097 bytes were read.

## Testing and performance

- xUnit v3 runs as an executable on Microsoft.Testing.Platform; on .NET 10, set the test runner in `global.json` and drop `Microsoft.NET.Test.Sdk` (VSTest mode is not supported with this setup). `[Theory]` with `[MemberData]` runs the 28 shared vectors. Pass `TestContext.Current.CancellationToken` to async code under test.
- Write tests that can fail: counting `Length` instead of runes, removing the size check, and the `int.MaxValue` overflow each failed a test. Stryker.NET automates mutation testing.
- Measure with BenchmarkDotNet, `dotnet-counters`, and `dotnet-trace`. Avoid allocations on hot paths (`Span<T>`, `ArrayPool<T>`), avoid LINQ in tight loops only when a profile says so, and use server GC for services.

## Deployment and anti-patterns

- Publish container images with the SDK (`dotnet publish -t:PublishContainer`) or a Dockerfile on the official images. Container publishing and chiseled images run as the non-root `app` user by default; in a Dockerfile on the regular images, add `USER $APP_UID`. Consider Native AOT for small, fast-starting services after testing reflection-heavy libraries. Configure health checks, graceful shutdown timeout, and OpenTelemetry.
- Anti-patterns: `.Result` or `.Wait()` on tasks; `async void`; ignoring nullable warnings with `!` instead of fixing the flow; culture-sensitive string comparison for identifiers; `string.Length` for user-visible limits; unchecked size arithmetic; `new HttpClient()` per request; `FromSqlRaw` with concatenation; suppressing analyzers globally; running on an unsupported runtime.

## Production readiness

- [ ] Supported runtime (.NET 10 LTS or 11 STS); SDK pinned in `global.json`; packages centrally managed and locked.
- [ ] Nullable on, warnings as errors, recommended analyzers on; tests run on Microsoft.Testing.Platform in CI.
- [ ] No vulnerable packages; SQL parameterized; no `BinaryFormatter`; secrets outside configuration files.
- [ ] Every outbound call has a timeout and cancellation; request bodies and streams are bounded.
- [ ] Non-root container, health checks, graceful shutdown, structured logs and traces.

## Implementation example

```csharp
public static async Task<byte[]> ReadAtMostAsync(Stream stream, int max, CancellationToken cancellationToken)
{
    ArgumentNullException.ThrowIfNull(stream);
    ArgumentOutOfRangeException.ThrowIfNegative(max);
    using var buffer = new MemoryStream();
    // Widen before adding one: max + 1 overflows when max is int.MaxValue.
    byte[] chunk = new byte[(int)Math.Min(8192L, (long)max + 1)];
    while (true)
    {
        int read = await stream.ReadAsync(chunk.AsMemory(), cancellationToken).ConfigureAwait(false);
        if (read == 0) return buffer.ToArray();
        if (buffer.Length + read > max) throw new InvalidDataException("input too large");
        buffer.Write(chunk, 0, read);
    }
}
```

The parser and bounded reader are in [`examples/languages/csharp`](../../examples/languages/README.md): 34 tests pass on .NET 10 with warnings as errors and the recommended analyzers, and no vulnerable packages are reported.

## References

- [.NET and .NET Core support policy](https://dotnet.microsoft.com/platform/support/policy/dotnet-core) and [.NET release notes](https://github.com/dotnet/core/tree/main/release-notes); checked 2026-12-07.
- [C# language reference: nullable reference types](https://learn.microsoft.com/dotnet/csharp/nullable-references) and [checked and unchecked](https://learn.microsoft.com/dotnet/csharp/language-reference/statements/checked-and-unchecked).
- [Code analysis overview](https://learn.microsoft.com/dotnet/fundamentals/code-analysis/overview) and [CA1711](https://learn.microsoft.com/dotnet/fundamentals/code-analysis/quality-rules/ca1711).
- [Character encoding in .NET (Rune)](https://learn.microsoft.com/dotnet/standard/base-types/character-encoding-introduction).
- [Auditing NuGet packages](https://learn.microsoft.com/nuget/concepts/auditing-packages) and [central package management](https://learn.microsoft.com/nuget/consume-packages/central-package-management).
- [BinaryFormatter migration guide](https://learn.microsoft.com/dotnet/standard/serialization/binaryformatter-migration-guide/).
- [xUnit v3 with Microsoft Testing Platform](https://xunit.net/docs/getting-started/v3/microsoft-testing-platform).
- NuGet data for xunit.v3, read 2026-12-07.
- Executable evidence: [language examples](../../examples/languages/README.md).

## Last reviewed

2026-12-07
