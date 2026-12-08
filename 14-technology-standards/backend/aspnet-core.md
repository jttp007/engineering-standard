---
id: technology.backend.aspnet-core
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-08
next_review: 2027-06-08
---
# ASP.NET Core

## Version context

Checked 2026-12-08:

- **Supported releases.** .NET 10 is the long-term support release (three years, to November 2028) and .NET 11 the standard-term release (two years from its November 2026 launch). .NET 10.0.15 (10 November 2026) is a security update; deploy the latest patch of whichever release you choose, and rebuild container images when a patch ships, because the runtime is in the image.
- **ASP.NET Core 11 changes that matter to services:** Minimal APIs gain asynchronous validation and C# 15 union types in JSON bodies; OpenAPI documents default to OpenAPI 3.2; Kestrel's HTTP/1.1 parser no longer throws an exception for each malformed request (it answers and records it); Zstandard response compression is on by default where compression is enabled; and `[ShortCircuit]` lets an endpoint skip the rest of the pipeline. Check the migration notes before moving a .NET 10 service, and re-run your contract tests: defaults such as compression change what clients receive.
- The tested example is [`examples/aspnet-core`](../../examples/aspnet-core/README.md): a Minimal API on .NET 10 with no package beyond the framework, 148 test cases run on SDK 10.0.115 (runtime 10.0.15) here. CI runs it on .NET 10.

## Recommended architecture and structure

- One web project with a `Build(args)` method that returns a configured but unstarted `WebApplication`, and a `Program.cs` that only calls `Build(args).Run()`. Tests call `Build` with overrides, start it on port 0, and talk to it over real sockets; `WebApplicationFactory` and `TestServer` are faster but skip Kestrel, so they cannot show limits, timeouts, or shutdown.
- Minimal APIs for small, explicit surfaces; controllers where filters and conventions already organise a large API. Either way, keep the endpoint table as data the tests can walk (`EndpointDataSource`).
- Keep domain logic out of endpoint delegates and away from `HttpContext`. Persistence and outbound clients are services with their own options.
- Bind each settings section to an options class with an `IValidateOptions<T>` and `ValidateOnStart()`, so a bad setting stops startup instead of failing the first request that reads it.

## Conventions and dependencies

- `Nullable`, `TreatWarningsAsErrors`, `AnalysisLevel latest`, and `Deterministic` in `Directory.Build.props`; a `global.json` that pins the SDK feature band; `InvariantGlobalization` unless you need culture data.
- Run `dotnet list package --vulnerable --include-transitive` in CI, and keep NuGet packages on the same major version as the framework.
- Pass `CancellationToken`s to every I/O call; in an endpoint that is `HttpContext.RequestAborted`. The example's test shows that a client disconnecting cancels the outbound call within 250 ms.
- Log with the JSON console formatter, scopes on, one request ID in a scope per request, and the route pattern (`RouteEndpoint.RoutePattern.RawText`) rather than the path and query.
- Validation messages name settings and fields, never values.

## Security requirements

- **Kestrel limits are not configuration by default.** Kestrel reads only endpoints and certificates from its `Kestrel` section; the example's test shows `Kestrel:Limits:MaxRequestHeadersTotalSize` in configuration leaving the 32 KiB default in place, and `AddServerHeader` still sending `Server: Kestrel`. Bind the section in `ConfigureKestrel` (`context.Configuration.GetSection("Kestrel:Limits").Bind(kestrel.Limits)`) or set the limits in code, and test that they arrived.
- **Limits to set:** `MaxRequestHeadersTotalSize`, `MaxRequestLineSize`, `RequestHeadersTimeout` (it is a total, so a slowloris client is cut off with Kestrel's own 408; a connection that sends nothing is closed without a byte), `KeepAliveTimeout` above the load balancer's idle timeout, `MaxRequestBodySize` as a ceiling with a smaller per-endpoint `RequestSizeLimit`, `MinRequestBodyDataRate` (its grace period must be more than one second), and `MaxConcurrentConnections`. Kestrel checks timeouts on a one-second heartbeat, so a 1-second timeout fires after 2 to 3 seconds.
- **Request bodies.** Minimal API body binding uses `JsonSerializerOptions.Web`: the example's tests show it matching names without regard to case, reading numbers from strings, ignoring unknown members, keeping the last duplicate name, and accepting any `+json` media type such as `application/merge-patch+json`. For a strict contract, check the media type exactly, refuse `Content-Encoding`, read the body yourself within the size limit, parse with `JsonDocument` (`AllowDuplicateProperties = false`, a `MaxDepth`), list unknown members by name, and deserialize with options built on `JsonSerializerOptions.Strict` (`NumberHandling.Strict`, `UnmappedMemberHandling.Disallow`). A `BadHttpRequestException` from the body read carries the right status: 413 over the limit, 408 for a body below the minimum rate.
- **Authentication and authorization.** Set a fallback authorization policy that requires an authenticated user, so every endpoint (and every unmatched path, which then gets 401 rather than 404) needs credentials unless it says `AllowAnonymous`; test it by walking the endpoint data source. Scope every lookup by tenant or owner and return identical 404s, checking existence before validating the query. Challenges are problem details with `WWW-Authenticate`. Use antiforgery when browsers send cookies. Follow the [authorization standard](../../06-security/authorization.md).
- **Errors.** `UseExceptionHandler` with `AddProblemDetails`; remove `traceId` and exception details in `CustomizeProblemDetails` and add your own request ID. The exception handler clears the headers of the response it replaces, so headers that must survive (request ID, security headers) are set in `Response.OnStarting` by middleware outside it, and the request-ID log scope must also be outside it so the error log carries the ID. A middleware that logs status after `next` must treat an exception passing through as a 500: the response still says 200 at that point. The Development environment's developer exception page shows exception messages to anyone who can reach it; never run Development outside a workstation.
- **Outbound calls.** `new HttpClient()` waits 100 seconds and follows redirects. Use `IHttpClientFactory` with a typed client on a `SocketsHttpHandler` (`AllowAutoRedirect = false`, no automatic decompression, `MaxConnectionsPerServer`, `PooledConnectionLifetime`), set `HttpClient.Timeout` to infinite and own one deadline with a linked `CancellationTokenSource` that covers headers and body, read with `HttpCompletionOption.ResponseHeadersRead` up to a byte limit, accept only the statuses you expect, and validate path segments before they go into the URL. Turn a cancellation into a timeout only when the caller's token is not cancelled.
- **Secrets.** Keep tokens as digests and connection strings in a secret store or environment, never in `appsettings.json` in source. Persist Data Protection keys outside the container when you use cookies or antiforgery.

## Testing strategy

- Start the real application on `http://127.0.0.1:0` with a captured `ILoggerProvider`, and use raw `TcpClient` connections for slow, partial, or oversized requests.
- Test every limit, the shutdown sequence, and the anti-patterns (web JSON defaults, unbound Kestrel limits, the default `HttpClient`, the Development error page) so a reader can see why the code is written as it is.
- Run the built application as a child process (`dotnet Projects.dll`) to test `SIGTERM`, exit codes, startup validation, and log order.
- xUnit v3 on Microsoft.Testing.Platform runs as an executable; pass `TestContext.Current.CancellationToken` to everything (the xUnit analyzer enforces it).
- Run timing tests on as few CPUs as CI has. On .NET the thread pool grows slowly; a test helper that blocks pool threads can starve Kestrel and the HTTP client.

## Performance considerations

- Never block on async code (`.Result`, `.Wait()`, `Thread.Sleep` in a request); thread-pool starvation shows up as timeouts everywhere at once.
- Reuse handlers through `IHttpClientFactory` or one long-lived `SocketsHttpHandler`; set `PooledConnectionLifetime` so DNS changes are picked up.
- Size database pools (EF Core `MaxPoolSize` or the provider's) against the server's limit divided by replicas, and bound background work with channels.
- Use `RequestSizeLimit` per endpoint, response compression only where it pays, and output caching only for anonymous, cacheable responses.
- Measure with `dotnet-counters` and `dotnet-trace` before tuning; set the container memory limit and let the GC read it.

## Deployment standards

- Publish framework-dependent images on the official `aspnet` runtime image (or chiseled variants) as a non-root user, with `ASPNETCORE_URLS` or `ASPNETCORE_HTTP_PORTS` set, and run `dotnet App.dll` directly so it receives `SIGTERM`.
- Shutdown sequence, tested in the example:
  1. `SIGTERM` triggers `ApplicationStopping`. A callback there that waits a few seconds keeps the server accepting while `/readyz` answers 503, so the load balancer stops routing first.
  2. Kestrel stops accepting, answers in-flight requests with `Connection: close`, and waits up to `HostOptions.ShutdownTimeout` (30 seconds by default; the example uses 10).
  3. When the timeout ends, requests still running have `RequestAborted` cancelled.
  4. Singletons such as pools are disposed after the server, when the host is disposed; the process exits with code 0.
- Keep the readiness delay plus the shutdown timeout below the platform's kill timeout (30 seconds on Kubernetes by default).
- Behind a proxy, use `ForwardedHeadersOptions` with `KnownProxies` or `KnownNetworks`; never trust forwarded headers from everyone.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Keep middleware order explicit and tested: request IDs and security headers, the exception handler, status-code pages, routing, authentication, authorization, rate limiting, then endpoints. Validate options at startup, pass `RequestAborted` through I/O, and give hosted services bounded concurrency and a stop path that honours the shutdown token.

## Common anti-patterns

- Trusting `JsonSerializerOptions.Web` binding as validation, or accepting any `+json` media type.
- Limits in `appsettings.json` that Kestrel never reads, and no test that checks them.
- `new HttpClient()` per call, or any client without a deadline, redirect policy, and response cap.
- Sync-over-async, and singletons that hold request state.
- Running the Development environment, or `UseDeveloperExceptionPage`, anywhere but a workstation.
- Logging `Request.Path` with its query, or exception messages in responses.
- Setting response headers before the exception handler and expecting them on a 500.
- Permissive CORS (`AllowAnyOrigin` with credentials), `AllowAnonymous` added by default, and forwarded headers trusted from anyone.
- Secrets in `appsettings.json` committed to source.

## Production readiness checklist

- [ ] Latest patch of .NET 10 (LTS) or .NET 11 (STS); vulnerable-package check clean; warnings as errors.
- [ ] Kestrel limits bound or set in code, and asserted by a test; `Server` header off.
- [ ] Bodies: exact media type, no encodings, per-endpoint size limit, strict parsing with duplicates refused.
- [ ] Fallback authorization policy; endpoint walk test; tenant-scoped lookups with identical 404s.
- [ ] Problem details without exception text; request ID and security headers on errors too; access log with route patterns.
- [ ] Outbound clients: factory-managed handler, no redirects, one deadline, response cap, validated path segments.
- [ ] Options validated at startup with messages that do not contain values.
- [ ] Readiness delay, shutdown timeout under the platform's limit, `SIGTERM` tested in a child process.
- [ ] Non-root image, forwarded headers restricted to known proxies, Data Protection keys persisted when cookies are used.

## Implementation examples

From [`examples/aspnet-core`](../../examples/aspnet-core/README.md). Limits that Kestrel would otherwise ignore, and a readiness delay before the server stops:

```csharp
builder.WebHost.ConfigureKestrel((context, kestrel) =>
{
    context.Configuration.GetSection("Kestrel:Limits").Bind(kestrel.Limits);
    kestrel.AddServerHeader = false;
    kestrel.Limits.MinRequestBodyDataRate = new MinDataRate(240, TimeSpan.FromSeconds(5));
});
builder.Services.AddAuthorizationBuilder()
    .SetFallbackPolicy(new AuthorizationPolicyBuilder().RequireAuthenticatedUser().Build());

var app = builder.Build();
app.Lifetime.ApplicationStopping.Register(() => Thread.Sleep(server.ReadinessDrainDelay));
app.Use(RequestIds);        // sets X-Request-Id in Response.OnStarting
app.Use(SecurityHeaders);   // likewise, so both survive the exception handler
app.UseExceptionHandler();
```

One deadline for the outbound call, linked to the request:

```csharp
using var deadline = CancellationTokenSource.CreateLinkedTokenSource(context.RequestAborted);
deadline.CancelAfter(options.Value.UpstreamTimeout);
try
{
    using var response = await http.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, deadline.Token);
    if (response.StatusCode != HttpStatusCode.OK) throw new UpstreamException($"upstream answered {(int)response.StatusCode}");
    var body = await ReadAtMostAsync(response.Content, MaxResponseBytes + 1, deadline.Token);
    // ...
}
catch (OperationCanceledException e) when (!context.RequestAborted.IsCancellationRequested)
{
    throw new UpstreamTimeoutException(e); // our deadline, not the client going away
}
```

## References

- [.NET support policy and releases](https://dotnet.microsoft.com/platform/support/policy/dotnet-core) (checked 2026-12-08)
- [What's new in ASP.NET Core 11](https://learn.microsoft.com/aspnet/core/release-notes/aspnetcore-11.0) (checked 2026-12-08)
- [Kestrel options and limits](https://learn.microsoft.com/aspnet/core/fundamentals/servers/kestrel/options)
- [Handle errors in ASP.NET Core APIs](https://learn.microsoft.com/aspnet/core/fundamentals/error-handling-api)
- [ASP.NET Core middleware order](https://learn.microsoft.com/aspnet/core/fundamentals/middleware/)
- [`IHttpClientFactory` guidance](https://learn.microsoft.com/dotnet/core/extensions/httpclient-factory)
- [ASP.NET Core example](../../examples/aspnet-core/README.md)

## Last reviewed

2026-12-08. Versions checked on that date; the example ran on .NET SDK 10.0.115 with runtime 10.0.15. Review again with each .NET security patch that touches Kestrel and when .NET 12 is previewed.
