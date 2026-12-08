using System.Text.RegularExpressions;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Routing;
using Microsoft.AspNetCore.Server.Kestrel.Core;
using Microsoft.Extensions.Options;
using Microsoft.Net.Http.Headers;

namespace Projects;

/// <summary>Limits Kestrel cannot read from the "Kestrel" section by itself.</summary>
public sealed class ServerOptions
{
    public const string Section = "Server";

    public double MinRequestBodyBytesPerSecond { get; set; } = 240;
    public TimeSpan MinRequestBodyGracePeriod { get; set; } = TimeSpan.FromSeconds(5);
    public TimeSpan ShutdownTimeout { get; set; } = TimeSpan.FromSeconds(10);

    /// <summary>
    /// How long /readyz answers 503 before the server stops accepting, so the
    /// load balancer can take the instance out first.
    /// </summary>
    public TimeSpan ReadinessDrainDelay { get; set; } = TimeSpan.FromSeconds(5);
}

public static partial class ProjectsApp
{
    public const string RequestIdHeader = "X-Request-Id";

    [GeneratedRegex("^[A-Za-z0-9._-]{1,64}$")]
    private static partial Regex SafeRequestId();

    /// <summary>
    /// Builds the application without starting it. Configuration comes from
    /// appsettings.json, the environment, and <paramref name="args"/>; tests
    /// pass overrides as arguments ("--Service:BodyLimitBytes=1024").
    /// </summary>
    public static WebApplication Build(string[] args, Action<WebApplicationBuilder>? configure = null)
    {
        var builder = WebApplication.CreateBuilder(new WebApplicationOptions
        {
            Args = args,
            ContentRootPath = AppContext.BaseDirectory,
        });
        configure?.Invoke(builder);

        var server = builder.Configuration.GetSection(ServerOptions.Section).Get<ServerOptions>() ?? new ServerOptions();
        builder.WebHost.ConfigureKestrel((context, kestrel) =>
        {
            // Kestrel reads only endpoints and certificates from its "Kestrel"
            // section; the limits there take effect only when bound like this.
            context.Configuration.GetSection("Kestrel:Limits").Bind(kestrel.Limits);
            kestrel.AddServerHeader = false;
            kestrel.Limits.MinRequestBodyDataRate = new MinDataRate(server.MinRequestBodyBytesPerSecond, server.MinRequestBodyGracePeriod);
        });
        builder.Services.Configure<HostOptions>(host => host.ShutdownTimeout = server.ShutdownTimeout);

        builder.Services.AddOptions<ServiceOptions>().BindConfiguration(ServiceOptions.Section).ValidateOnStart();
        builder.Services.AddSingleton<IValidateOptions<ServiceOptions>, ServiceOptionsValidator>();
        builder.Services.AddSingleton<TokenTable>();
        builder.Services.AddSingleton(_ => new ProjectStore());
        builder.Services.AddHttpClient<RatesClient>((services, http) =>
            {
                var service = services.GetRequiredService<IOptions<ServiceOptions>>().Value;
                http.BaseAddress = new Uri(service.RatesUrl!.ToString().TrimEnd('/') + "/");
                // RatesClient sets its own deadline; HttpClient's default is 100 seconds.
                http.Timeout = Timeout.InfiniteTimeSpan;
            })
            .ConfigurePrimaryHttpMessageHandler(services =>
                RatesClient.CreateHandler(services.GetRequiredService<IOptions<ServiceOptions>>().Value.UpstreamTimeout));

        builder.Services.AddProblemDetails(problems => problems.CustomizeProblemDetails = context =>
        {
            // Fixed titles and a request ID; never an exception message.
            context.ProblemDetails.Detail = null;
            context.ProblemDetails.Extensions.Remove("traceId");
            context.ProblemDetails.Extensions.Remove("exception");
            context.ProblemDetails.Extensions["requestId"] = context.HttpContext.TraceIdentifier;
        });
        builder.Services.AddAuthentication(TokenAuthenticationHandler.SchemeName)
            .AddScheme<Microsoft.AspNetCore.Authentication.AuthenticationSchemeOptions, TokenAuthenticationHandler>(TokenAuthenticationHandler.SchemeName, null);
        builder.Services.AddAuthorizationBuilder()
            // Deny by default: every endpoint, and every path that matches none,
            // needs a token unless it says [AllowAnonymous].
            .SetFallbackPolicy(new AuthorizationPolicyBuilder().RequireAuthenticatedUser().Build());

        var app = builder.Build();

        // ApplicationStopping callbacks run before the server stops listening:
        // readiness turns 503 here and new requests are still served.
        app.Lifetime.ApplicationStopping.Register(() =>
        {
            if (server.ReadinessDrainDelay > TimeSpan.Zero) Thread.Sleep(server.ReadinessDrainDelay);
        });

        // Outermost, so the exception handler logs inside the request-ID
        // scope; both set headers when the response starts, because the
        // exception handler clears the headers of the response it replaces.
        app.Use(RequestIds);
        app.Use(SecurityHeaders);
        app.UseExceptionHandler();
        app.UseStatusCodePages();
        app.UseRouting();
        app.UseAuthentication();
        app.UseAuthorization();
        app.Use(AccessLog);
        MapEndpoints(app);
        return app;
    }

    private static async Task RequestIds(HttpContext context, RequestDelegate next)
    {
        var inbound = context.Request.Headers[RequestIdHeader];
        context.TraceIdentifier = inbound.Count == 1 && SafeRequestId().IsMatch(inbound[0]!) ? inbound[0]! : Guid.NewGuid().ToString("N");
        var id = context.TraceIdentifier;
        context.Response.OnStarting(() =>
        {
            context.Response.Headers[RequestIdHeader] = id;
            return Task.CompletedTask;
        });
        var logger = context.RequestServices.GetRequiredService<ILoggerFactory>().CreateLogger("Projects.Request");
        using (logger.BeginScope("{requestId}", id))
        {
            await next(context);
        }
    }

    private static Task SecurityHeaders(HttpContext context, RequestDelegate next)
    {
        context.Response.OnStarting(() =>
        {
            var headers = context.Response.Headers;
            headers.ContentSecurityPolicy = "default-src 'none'; frame-ancestors 'none'";
            headers.XContentTypeOptions = "nosniff";
            headers.XFrameOptions = "DENY";
            headers["Referrer-Policy"] = "no-referrer";
            headers.CacheControl = "no-store";
            return Task.CompletedTask;
        });
        return next(context);
    }

    /// <summary>One line per request with the route pattern, never the URL.</summary>
    private static async Task AccessLog(HttpContext context, RequestDelegate next)
    {
        var started = TimeProvider.System.GetTimestamp();
        var failed = false;
        try
        {
            await next(context);
        }
        catch
        {
            // The status is still 200 here; the exception handler outside
            // will answer 500, so log that rather than a success.
            failed = true;
            throw;
        }
        finally
        {
            var route = (context.GetEndpoint() as RouteEndpoint)?.RoutePattern.RawText ?? "(none)";
            var status = failed && !context.Response.HasStarted ? StatusCodes.Status500InternalServerError : context.Response.StatusCode;
            context.RequestServices.GetRequiredService<ILoggerFactory>().CreateLogger("Projects.Access").LogInformation(
                "request {Method} {Route} {Status} {DurationMs} {Aborted}", context.Request.Method, route,
                status, (long)TimeProvider.System.GetElapsedTime(started).TotalMilliseconds,
                context.RequestAborted.IsCancellationRequested);
        }
    }

    private static void MapEndpoints(WebApplication app)
    {
        app.MapGet("/livez", () => TypedResults.Ok(new { status = "ok" })).AllowAnonymous();
        app.MapGet("/readyz", (IHostApplicationLifetime lifetime) => lifetime.ApplicationStopping.IsCancellationRequested
            ? Problems.Of(StatusCodes.Status503ServiceUnavailable)
            : TypedResults.Ok(new { status = "ready" })).AllowAnonymous();

        var bodyLimit = app.Services.GetRequiredService<IOptions<ServiceOptions>>().Value.BodyLimitBytes;
        app.MapPost("/projects", CreateAsync).WithMetadata(new RequestSizeLimitAttribute(bodyLimit));
        app.MapGet("/projects/{id}", (string id, HttpContext context, ProjectStore store) =>
            store.Find(TokenAuthenticationHandler.IdentityOf(context.User).TenantId, id) is { } project
                ? TypedResults.Ok(project.View())
                : Problems.Of(StatusCodes.Status404NotFound));
        app.MapGet("/projects/{id}/budget", BudgetAsync);
    }

    private static async Task<IResult> CreateAsync(HttpContext context, ProjectStore store)
    {
        var request = context.Request;
        if (!MediaTypeHeaderValue.TryParse(request.ContentType, out var mediaType)
            || !mediaType.MediaType.Equals("application/json", StringComparison.OrdinalIgnoreCase)
            || (request.Headers.ContentEncoding.Count > 0 && !request.Headers.ContentEncoding.ToString().Equals("identity", StringComparison.OrdinalIgnoreCase)))
        {
            return Problems.Of(StatusCodes.Status415UnsupportedMediaType);
        }
        byte[] body;
        try
        {
            using var buffer = new MemoryStream();
            await request.Body.CopyToAsync(buffer, context.RequestAborted);
            body = buffer.ToArray();
        }
        catch (Microsoft.AspNetCore.Http.BadHttpRequestException e)
        {
            // 413 past the endpoint's size limit; 408 when the client sends too slowly.
            return Problems.Of(e.StatusCode);
        }
        var (value, status, errors) = CreateProject.Parse(body);
        if (value is null)
        {
            return Problems.Of(status, errors);
        }
        var project = store.Create(TokenAuthenticationHandler.IdentityOf(context.User), value.Name!, value.BudgetCents!.Value);
        return TypedResults.Created($"/projects/{project.Id}", project.View());
    }

    /// <summary>
    /// Converts in decimal and rounds half away from zero. Math.Round on a
    /// double rounds half to even and works on a binary approximation, so
    /// 100 x 1.005 would come out as 100, not 101.
    /// </summary>
    public static long AmountMinor(long cents, double rate) =>
        (long)decimal.Round(cents * (decimal)rate, 0, MidpointRounding.AwayFromZero);

    private static async Task<IResult> BudgetAsync(string id, HttpContext context, ProjectStore store, RatesClient rates,
        ILoggerFactory loggers)
    {
        var project = store.Find(TokenAuthenticationHandler.IdentityOf(context.User).TenantId, id);
        if (project is null)
        {
            return Problems.Of(StatusCodes.Status404NotFound);
        }
        var (currency, errors) = CreateProject.ParseBudgetQuery(context.Request.Query);
        if (currency is null)
        {
            return Problems.Of(StatusCodes.Status422UnprocessableEntity, errors);
        }
        var logger = loggers.CreateLogger("Projects.Upstream");
        try
        {
            // RequestAborted: a client that goes away cancels the outbound call.
            var rate = await rates.RateAsync(currency, context.RequestAborted);
            return TypedResults.Ok(new { currency, amountMinor = AmountMinor(project.BudgetCents, rate) });
        }
        catch (UpstreamTimeoutException)
        {
            logger.LogWarning("upstream timeout");
            return Problems.Of(StatusCodes.Status504GatewayTimeout);
        }
        catch (UpstreamException e)
        {
            logger.LogWarning("upstream error: {Reason}", e.Message);
            return Problems.Of(StatusCodes.Status502BadGateway);
        }
    }
}
