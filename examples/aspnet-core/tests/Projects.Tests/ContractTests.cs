using Microsoft.Extensions.Configuration;
using System.IO.Compression;
using System.Net.Sockets;
using System.Text;
using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Routing;
using Microsoft.AspNetCore.Server.Kestrel.Core;
using Microsoft.Extensions.Options;

namespace Projects.Tests;

public sealed class ContractFixture : IAsyncLifetime
{
    public TestUpstream Upstream { get; private set; } = null!;
    public RunningApp Running { get; private set; } = null!;

    public async ValueTask InitializeAsync()
    {
        Upstream = await TestUpstream.StartAsync();
        Running = await RunningApp.StartAsync(Upstream.Url, "--Service:UpstreamTimeout=00:00:00.300", "--Service:BodyLimitBytes=1024");
    }

    public async ValueTask DisposeAsync()
    {
        await Running.DisposeAsync();
        await Upstream.DisposeAsync();
    }
}

public sealed class ContractTests(ContractFixture fixture) : IClassFixture<ContractFixture>, IDisposable
{
    private const string WellFormedId = "0199a1b2-c3d4-7e5f-8a9b-0c1d2e3f4a5b";
    private readonly Api api = fixture.Running.Api();
    private TestUpstream Upstream => fixture.Upstream;
    private CapturedLogs Logs => fixture.Running.Logs;

    public void Dispose()
    {
        Upstream.Reset();
        api.Dispose();
    }

    [Fact]
    public async Task TheProductionLimitsFromAppSettingsReachKestrel()
    {
        await using var running = await RunningApp.StartAsync(Upstream.Url);
        var limits = running.Service<IOptions<KestrelServerOptions>>().Value;
        Assert.False(limits.AddServerHeader);
        Assert.Equal(16384, limits.Limits.MaxRequestHeadersTotalSize);
        Assert.Equal(TimeSpan.FromSeconds(10), limits.Limits.RequestHeadersTimeout);
        Assert.Equal(TimeSpan.FromSeconds(65), limits.Limits.KeepAliveTimeout);
        Assert.Equal(1_048_576, limits.Limits.MaxRequestBodySize);
        Assert.Equal(240, limits.Limits.MinRequestBodyDataRate!.BytesPerSecond);
        Assert.Equal(TimeSpan.FromSeconds(5), limits.Limits.MinRequestBodyDataRate.GracePeriod);
        Assert.Equal(TimeSpan.FromSeconds(10), running.Service<IOptions<HostOptions>>().Value.ShutdownTimeout);
        // The tests turn the readiness delay off; production keeps 5 seconds.
        var settings = new ConfigurationBuilder().AddJsonFile(Path.Combine(AppContext.BaseDirectory, "appsettings.json")).Build();
        Assert.Equal(TimeSpan.FromSeconds(5), settings.GetSection(ServerOptions.Section).Get<ServerOptions>()!.ReadinessDrainDelay);
        var service = running.Service<IOptions<ServiceOptions>>().Value;
        Assert.Equal(TimeSpan.FromSeconds(2), service.UpstreamTimeout);
        Assert.Equal(16384, service.BodyLimitBytes);
    }

    [Fact]
    public async Task ProbesArePublic()
    {
        Assert.Equal("ok", (string)(await api.GetAsync("/livez")).Json()["status"]!);
        Assert.Equal("ready", (string)(await api.GetAsync("/readyz")).Json()["status"]!);
    }

    [Fact]
    public async Task EveryEndpointOutsideThePublicListRequiresAToken()
    {
        var endpoints = fixture.Running.Service<EndpointDataSource>().Endpoints.OfType<RouteEndpoint>().ToList();
        Assert.NotEmpty(endpoints);
        var anonymous = endpoints.Where(e => e.Metadata.GetMetadata<IAllowAnonymous>() is not null)
            .Select(e => e.RoutePattern.RawText).Order().ToList();
        Assert.Equal(["/livez", "/readyz"], anonymous);
        foreach (var endpoint in endpoints.Where(e => e.Metadata.GetMetadata<IAllowAnonymous>() is null))
        {
            var path = endpoint.RoutePattern.RawText!.Replace("{id}", WellFormedId, StringComparison.Ordinal);
            var method = endpoint.Metadata.GetMetadata<HttpMethodMetadata>()!.HttpMethods.Single();
            (await api.SendAsync(new HttpMethod(method), path, method == "POST" ? "{}" : null)).Problem(401);
        }
        foreach (var path in new[] { "/admin", "/projects", "/swagger/index.html", "/favicon.ico" })
        {
            (await api.GetAsync(path)).Problem(401);
        }
    }

    [Fact]
    public async Task UnauthorizedIsAProblemWithABearerChallenge()
    {
        var path = "/projects/" + WellFormedId;
        foreach (var headers in new[]
        {
            Array.Empty<string>(),
            ["Authorization", "Bearer wrong-token-0123456789"],
            ["Authorization", "Basic " + Convert.ToBase64String(Encoding.UTF8.GetBytes("user:pass"))],
            ["Authorization", "Bearer short"],
            ["Authorization", "Bearer " + Tokens.A + " extra"],
            ["Authorization", "bearer " + Tokens.A],
        })
        {
            var response = await api.GetAsync(path, headers);
            response.Problem(401);
            Assert.Equal("Bearer realm=\"api\"", response.Header("WWW-Authenticate"));
        }
    }

    [Fact]
    public async Task CreateReturnsLocationAndOnlyPublicFields()
    {
        var response = await api.PostAsync("/projects", "{\"name\":\"  Apollo  \",\"budgetCents\":100}", "token", Tokens.A);
        Assert.Equal(201, response.Code);
        var body = response.Json().AsObject();
        Assert.Equal(["budgetCents", "id", "name"], body.Select(p => p.Key).Order());
        Assert.Equal("Apollo", (string)body["name"]!);
        Assert.Equal($"/projects/{body["id"]}", response.Header("Location"));
        // Another user in the same tenant reads the same view.
        var read = await api.GetAsync($"/projects/{body["id"]}", "token", Tokens.A2);
        Assert.Equal(body.ToJsonString(), read.Json().ToJsonString());
    }

    [Fact]
    public async Task CreateRejectsWhatTheSchemaDoesNotAllow()
    {
        var cases = new Dictionary<string, string[]>
        {
            ["{\"name\":\"x\",\"budgetCents\":1,\"tenantId\":\"tenant-b\"}"] = ["/tenantId"],
            ["{\"name\":\"x\",\"budgetCents\":1,\"Name\":\"y\"}"] = ["/Name"],
            ["{\"name\":\"x\",\"budgetCents\":\"100\"}"] = ["/budgetCents"],
            ["{\"name\":\"x\",\"budgetCents\":1.5}"] = ["/budgetCents"],
            ["{\"name\":\"x\",\"budgetCents\":5.0}"] = ["/budgetCents"],
            ["{\"name\":\"x\",\"budgetCents\":1e3}"] = ["/budgetCents"],
            ["{\"name\":\"x\",\"budgetCents\":true}"] = ["/budgetCents"],
            ["{\"name\":\"x\",\"budgetCents\":null}"] = ["/budgetCents"],
            ["{\"name\":\"x\",\"budgetCents\":-1}"] = ["/budgetCents"],
            ["{\"name\":\"x\",\"budgetCents\":1000000001}"] = ["/budgetCents"],
            ["{\"name\":null,\"budgetCents\":1}"] = ["/name"],
            ["{\"name\":7,\"budgetCents\":1}"] = ["/name"],
            ["{\"name\":true,\"budgetCents\":1}"] = ["/name"],
            ["{\"name\":[\"x\"],\"budgetCents\":1}"] = ["/name"],
            ["{\"name\":\"   \",\"budgetCents\":1}"] = ["/name"],
            ["{\"name\":\"" + new string('é', 101) + "\",\"budgetCents\":1}"] = ["/name"],
            ["{}"] = ["/budgetCents", "/name"],
            ["{\"name\":\"x\",\"budgetCents\":1,\"a/b~c\":1}"] = ["/a~1b~0c"],
            ["[]"] = [""],
            ["null"] = [""],
        };
        foreach (var (body, pointers) in cases)
        {
            var response = await api.PostAsync("/projects", body, "token", Tokens.A);
            var problem = response.Problem(422);
            Assert.Equal("Unprocessable Entity", (string)problem["title"]!);
            Assert.True(pointers.SequenceEqual(response.Pointers()), $"{body}: {response.Body}");
        }
        Assert.Equal(201, (await api.PostAsync("/projects", "{\"name\":\"" + new string('é', 100) + "\",\"budgetCents\":0}", "token", Tokens.A)).Code);
        // The messages say what is wrong, not just where.
        var details = new Dictionary<string, string>
        {
            ["{\"name\":\"x\",\"budgetCents\":1,\"tenantId\":\"b\"}"] = "is not allowed",
            ["{\"name\":\"x\",\"budgetCents\":\"5\"}"] = "has the wrong type",
            ["{\"name\":\"x\",\"budgetCents\":-1}"] = "must be between 0 and 1000000000",
            ["{\"budgetCents\":1}"] = "is required",
        };
        foreach (var (body, detail) in details)
        {
            var errors = (await api.PostAsync("/projects", body, "token", Tokens.A)).Problem(422)["errors"]!.AsArray();
            Assert.Equal(detail, (string)errors[0]!["detail"]!);
        }
    }

    [Fact]
    public async Task ErrorsNeverEchoTheSubmittedValue()
    {
        foreach (var body in new[]
        {
            "{\"name\":[\"SECRET-1\"],\"budgetCents\":1}",
            "{\"name\":\"x\",\"budgetCents\":\"SECRET-2\"}",
            "{\"name\":\"x\",\"budgetCents\":1,\"role\":\"SECRET-3\"}",
            "{\"name\":\"" + string.Concat(Enumerable.Repeat("SECRET-4", 20)) + "\",\"budgetCents\":1}",
            "{\"name\":\"SECRET-5\",\"budgetCents\":",
            "{\"name\":\"SECRET-6\",\"budgetCents\":1} {\"SECRET-7\":1}",
        })
        {
            var response = await api.PostAsync("/projects", body, "token", Tokens.A);
            Assert.Contains(response.Code, new[] { 400, 422 });
            Assert.DoesNotContain("SECRET", response.Body, StringComparison.Ordinal);
        }
    }

    [Fact]
    public async Task MalformedJsonAndDuplicateNamesAreABadRequest()
    {
        foreach (var body in new[]
        {
            "{\"name\":\"x\",\"budgetCents\":1} {}",
            "{\"name\":\"x\",\"budgetCents\":1",
            "{'name':'x'}",
            "{\"name\":\"x\",\"name\":\"y\",\"budgetCents\":1}",
            "{\"name\":\"x\",\"budgetCents\":1,\"\\u006eame\":\"y\"}",
            "",
        })
        {
            (await api.PostAsync("/projects", body, "token", Tokens.A)).Problem(400);
        }
    }

    [Fact]
    public async Task BodyOverTheLimitIs413()
    {
        var big = "{\"name\":\"" + new string('x', 2000) + "\",\"budgetCents\":1}";
        var declared = (await api.PostAsync("/projects", big, "token", Tokens.A)).Problem(413);
        Assert.Equal("Content Too Large", (string)declared["title"]!);
        // No Content-Length: the body is sent chunked and cut off while it is read.
        using var chunked = new HttpRequestMessage(HttpMethod.Post, "/projects")
        {
            Content = new StreamContent(new MemoryStream(Encoding.UTF8.GetBytes(big))),
        };
        chunked.Content.Headers.ContentType = new("application/json");
        chunked.Headers.Authorization = new("Bearer", Tokens.A);
        chunked.Headers.TransferEncodingChunked = true;
        (await api.SendAsync(chunked)).Problem(413);
        // Anonymous clients are refused before the body is read.
        (await api.PostAsync("/projects", big)).Problem(401);
    }

    [Fact]
    public async Task ADeclaredLengthOverTheLimitIsRefusedBeforeTheBodyArrives()
    {
        using var socket = new TcpClient();
        await socket.ConnectAsync("127.0.0.1", fixture.Running.Port, TestContext.Current.CancellationToken);
        var stream = socket.GetStream();
        await stream.WriteAsync(Encoding.ASCII.GetBytes("POST /projects HTTP/1.1\r\nHost: localhost\r\n"
            + $"Authorization: Bearer {Tokens.A}\r\nContent-Type: application/json\r\nContent-Length: 2000\r\n\r\n"), TestContext.Current.CancellationToken);
        // No body is sent: the answer must not wait for it.
        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(TestContext.Current.CancellationToken);
        timeout.CancelAfter(TimeSpan.FromSeconds(2));
        var head = new byte[12];
        await stream.ReadExactlyAsync(head, timeout.Token);
        Assert.Equal("HTTP/1.1 413", Encoding.ASCII.GetString(head));
    }

    [Fact]
    public async Task OnlyUncompressedJsonIsAccepted()
    {
        const string valid = "{\"name\":\"x\",\"budgetCents\":1}";
        foreach (var type in new[] { "text/plain", "application/json-seq", "application/merge-patch+json", "application/vnd.example+json" })
        {
            (await api.PostAsync("/projects", valid, "token", Tokens.A, "Content-Type", type)).Problem(415);
        }
        using var gzipped = new MemoryStream();
        await using (var gzip = new GZipStream(gzipped, CompressionLevel.Fastest, leaveOpen: true))
        {
            await gzip.WriteAsync(Encoding.UTF8.GetBytes(valid), TestContext.Current.CancellationToken);
        }
        using var request = new HttpRequestMessage(HttpMethod.Post, "/projects") { Content = new ByteArrayContent(gzipped.ToArray()) };
        request.Content.Headers.ContentType = new("application/json");
        request.Content.Headers.ContentEncoding.Add("gzip");
        request.Headers.Authorization = new("Bearer", Tokens.A);
        (await api.SendAsync(request)).Problem(415);
        Assert.Equal(201, (await api.PostAsync("/projects", valid, "token", Tokens.A, "Content-Type", "application/json; charset=utf-8")).Code);
    }

    [Fact]
    public async Task NotFoundLooksTheSameForOtherTenantsMissingAndMalformedIds()
    {
        var id = await api.CreateAsync(Tokens.A, "Apollo", 100);
        static string WithoutRequestId(ApiResponse response)
        {
            var problem = response.Problem(404);
            problem.Remove("requestId");
            return problem.ToJsonString();
        }
        var expected = WithoutRequestId(await api.GetAsync("/projects/" + id, "token", Tokens.B));
        foreach (var path in new[] { "/projects/" + WellFormedId, "/projects/not-an-id", "/projects/" + id.ToUpperInvariant(), $"/projects/{id}/budget?currency=EUR" })
        {
            Assert.Equal(expected, WithoutRequestId(await api.GetAsync(path, "token", Tokens.B)));
        }
    }

    [Fact]
    public async Task UnknownRoutesAndMethodsAreProblems()
    {
        var id = await api.CreateAsync(Tokens.A, "Apollo", 100);
        (await api.GetAsync("/admin", "token", Tokens.A)).Problem(404);
        var wrongMethod = await api.SendAsync(HttpMethod.Delete, "/projects/" + id, null, "token", Tokens.A);
        wrongMethod.Problem(405);
        Assert.Equal("GET", wrongMethod.Header("Allow"));
    }

    [Fact]
    public async Task SecurityHeadersOnSuccessAndErrors()
    {
        var id = await api.CreateAsync(Tokens.A, "Apollo", 100);
        Upstream.Respond(TestUpstream.Answer(500, "{}"));
        var responses = new Dictionary<int, ApiResponse>
        {
            [200] = await api.GetAsync("/projects/" + id, "token", Tokens.A),
            [401] = await api.GetAsync("/projects/" + id),
            [404] = await api.GetAsync("/nope", "token", Tokens.A),
            [415] = await api.PostAsync("/projects", "{}", "token", Tokens.A, "Content-Type", "text/plain"),
            [422] = await api.PostAsync("/projects", "{}", "token", Tokens.A),
            [502] = await api.GetAsync($"/projects/{id}/budget?currency=EUR", "token", Tokens.A),
        };
        foreach (var (status, response) in responses)
        {
            Assert.Equal(status, response.Code);
            Assert.Equal("default-src 'none'; frame-ancestors 'none'", response.Header("Content-Security-Policy"));
            Assert.Equal("nosniff", response.Header("X-Content-Type-Options"));
            Assert.Equal("DENY", response.Header("X-Frame-Options"));
            Assert.Equal("no-referrer", response.Header("Referrer-Policy"));
            Assert.Equal("no-store", response.Header("Cache-Control"));
            Assert.Null(response.Header("Server"));
            Assert.Null(response.Header("X-Powered-By"));
        }
    }

    [Fact]
    public async Task RequestIdIsReusedOnlyWhenSafe()
    {
        var safe = await api.GetAsync("/nope", "X-Request-Id", "edge-123.abc_D", "token", Tokens.A);
        Assert.Equal("edge-123.abc_D", safe.Header("X-Request-Id"));
        Assert.Equal("edge-123.abc_D", (string)safe.Problem(404)["requestId"]!);
        foreach (var unsafeId in new[] { "<script>", new string('a', 65), "a b" })
        {
            var replaced = await api.GetAsync("/nope", "X-Request-Id", unsafeId, "token", Tokens.A);
            Assert.Matches("^[0-9a-f]{32}$", replaced.Header("X-Request-Id"));
            Assert.Equal(replaced.Header("X-Request-Id"), (string)replaced.Problem(404)["requestId"]!);
        }
    }

    [Fact]
    public async Task BudgetQueryIsStrict()
    {
        var id = await api.CreateAsync(Tokens.A, "Apollo", 100);
        foreach (var (query, pointers) in new (string, string[])[]
        {
            ("", ["/currency"]),
            ("?currency=USD", ["/currency"]),
            ("?currency=eur", ["/currency"]),
            ("?currency=EUR&currency=GBP", ["/currency"]),
            ("?currency=EUR&debug=1", ["/debug"]),
        })
        {
            var response = await api.GetAsync($"/projects/{id}/budget{query}", "token", Tokens.A);
            response.Problem(422);
            Assert.Equal(pointers, response.Pointers());
            // Another tenant's project is not found before its query is checked.
            (await api.GetAsync($"/projects/{id}/budget{query}", "token", Tokens.B)).Problem(404);
        }
    }

    [Fact]
    public async Task BudgetIsConverted()
    {
        var id = await api.CreateAsync(Tokens.A, "Apollo", 101);
        string? path = null;
        Upstream.Respond(async context =>
        {
            path = context.Request.Path + context.Request.QueryString;
            await TestUpstream.Answer(200, "{\"rate\":1.5}")(context);
        });
        var response = await api.GetAsync($"/projects/{id}/budget?currency=GBP", "token", Tokens.A);
        Assert.Equal(200, response.Code);
        Assert.Equal("{\"currency\":\"GBP\",\"amountMinor\":152}", response.Json().ToJsonString());
        Assert.Equal("/rates/GBP", path);
    }

    [Fact]
    public async Task AnUpstreamThatNeverAnswersIs504AfterTheDeadlineAndTheCallIsCancelled()
    {
        var id = await api.CreateAsync(Tokens.A, "Apollo", 100);
        var cancelled = new TaskCompletionSource();
        Upstream.Respond(async context =>
        {
            try { await Task.Delay(Timeout.Infinite, context.RequestAborted); }
            catch (OperationCanceledException) { cancelled.TrySetResult(); }
        });
        var started = TimeProvider.System.GetTimestamp();
        (await api.GetAsync($"/projects/{id}/budget?currency=EUR", "token", Tokens.A)).Problem(504);
        var took = TimeProvider.System.GetElapsedTime(started);
        Assert.InRange(took, TimeSpan.FromMilliseconds(250), TimeSpan.FromSeconds(2));
        await cancelled.Task.WaitAsync(TimeSpan.FromSeconds(2), TestContext.Current.CancellationToken);
        Assert.Contains(await Logs.WaitForAsync("upstream timeout"), e => e.Level == LogLevel.Warning);
    }

    [Fact]
    public async Task UpstreamFailuresAre502AndLoggedButNotQuoted()
    {
        var followed = false;
        var cases = new Dictionary<string, RequestDelegate>
        {
            ["500"] = TestUpstream.Answer(500, "SECRET upstream stack trace"),
            ["404 with a valid body"] = TestUpstream.Answer(404, "{\"rate\":0.5}"),
            ["wrong type"] = TestUpstream.Answer(200, "{\"rate\":\"SECRET\"}"),
            ["negative rate"] = TestUpstream.Answer(200, "{\"rate\":-1}"),
            ["missing rate"] = TestUpstream.Answer(200, "{\"value\":0.5}"),
            ["not JSON"] = TestUpstream.Answer(200, "SECRET <html>"),
            ["too large"] = TestUpstream.Answer(200, "{\"rate\":0.5,\"pad\":\"" + new string('x', 100_000) + "\"}"),
            // The target would have answered 200: following it would succeed.
            ["redirect"] = async context =>
            {
                if (context.Request.Path.StartsWithSegments("/elsewhere"))
                {
                    followed = true;
                    await TestUpstream.Answer(200, "{\"rate\":0.5}")(context);
                    return;
                }
                context.Response.Redirect("/elsewhere/rates/EUR");
            },
        };
        var id = await api.CreateAsync(Tokens.A, "Apollo", 100);
        foreach (var (name, handler) in cases)
        {
            Upstream.Respond(handler);
            var before = Logs.Matching("upstream error").Count;
            var response = await api.GetAsync($"/projects/{id}/budget?currency=EUR", "token", Tokens.A);
            response.Problem(502);
            Assert.DoesNotContain("SECRET", response.Body, StringComparison.Ordinal);
            Assert.DoesNotContain("upstream", response.Body, StringComparison.OrdinalIgnoreCase);
            var after = Logs.Matching("upstream error");
            Assert.True(after.Count > before, name);
            Assert.Equal(LogLevel.Warning, after[^1].Level);
        }
        Assert.False(followed);
    }

    [Fact]
    public async Task AClientThatDisconnectsCancelsTheUpstreamCallQuietly()
    {
        var id = await api.CreateAsync(Tokens.A, "Apollo", 100);
        var entered = new TaskCompletionSource();
        var cancelled = new TaskCompletionSource();
        Upstream.Respond(async context =>
        {
            entered.TrySetResult();
            try { await Task.Delay(TimeSpan.FromSeconds(5), context.RequestAborted); }
            catch (OperationCanceledException) { cancelled.TrySetResult(); }
        });
        using (var socket = new TcpClient())
        {
            await socket.ConnectAsync("127.0.0.1", fixture.Running.Port, TestContext.Current.CancellationToken);
            await socket.GetStream().WriteAsync(Encoding.ASCII.GetBytes($"GET /projects/{id}/budget?currency=EUR HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer {Tokens.A}\r\nX-Request-Id: disconnect-1\r\n\r\n"), TestContext.Current.CancellationToken);
            await entered.Task.WaitAsync(TimeSpan.FromSeconds(2), TestContext.Current.CancellationToken);
        }
        // Well before the 300 ms deadline: the client's disconnect cancelled it.
        var started = TimeProvider.System.GetTimestamp();
        await cancelled.Task.WaitAsync(TimeSpan.FromSeconds(2), TestContext.Current.CancellationToken);
        Assert.True(TimeProvider.System.GetElapsedTime(started) < TimeSpan.FromMilliseconds(250));
        // The fixture's log is shared with other tests (some log upstream
        // warnings on purpose), so look only at this request's entries.
        var line = await Logs.WaitForAsync(e => e.RequestId == "disconnect-1" && e.Category == "Projects.Access");
        Assert.StartsWith("request GET /projects/{id}/budget ", line.Message, StringComparison.Ordinal);
        Assert.EndsWith(" True", line.Message, StringComparison.Ordinal); // Aborted
        Assert.DoesNotContain(Logs.Entries, e => e.RequestId == "disconnect-1" && e.Level >= LogLevel.Warning);
    }

    [Fact]
    public async Task ReadinessFollowsTheApplicationButLivenessDoesNot()
    {
        await using var running = await RunningApp.StartAsync(Upstream.Url, "--Server:ReadinessDrainDelay=00:00:01.500");
        using var client = running.Api();
        Assert.Equal(200, (await client.GetAsync("/readyz")).Code);
        var stop = Task.Run(() => running.App.StopAsync(TestContext.Current.CancellationToken), TestContext.Current.CancellationToken);
        // During the delay the server still answers, and readiness is 503.
        var deadline = DateTime.UtcNow.AddSeconds(1);
        var ready = await client.GetAsync("/readyz");
        while (ready.Code == 200 && DateTime.UtcNow < deadline)
        {
            await Task.Delay(20, TestContext.Current.CancellationToken);
            ready = await client.GetAsync("/readyz");
        }
        ready.Problem(503);
        Assert.Equal(200, (await client.GetAsync("/livez")).Code);
        await stop;
    }

    [Fact]
    public async Task StoppingWithoutADelayIsImmediate()
    {
        await using var running = await RunningApp.StartAsync(Upstream.Url);
        using var client = running.Api();
        Assert.Equal(200, (await client.GetAsync("/readyz")).Code);
        var stopping = running.App.StopAsync(TestContext.Current.CancellationToken);
        // ApplicationStopping is signalled before the server stops; the probe
        // sees it through the lifetime, not through a request.
        Assert.True(running.Service<IHostApplicationLifetime>().ApplicationStopping.IsCancellationRequested);
        await stopping;
    }

    [Fact]
    public async Task TheAccessLogUsesTheRoutePatternNotTheUrl()
    {
        var id = await api.CreateAsync(Tokens.A, "Apollo", 100);
        await api.GetAsync($"/projects/{id}/budget?currency=EUR&api_key=SECRET", "token", Tokens.A, "X-Request-Id", "access-log-check");
        var line = await Logs.WaitForAsync(e => e.RequestId == "access-log-check" && e.Category == "Projects.Access");
        Assert.StartsWith("request GET /projects/{id}/budget 422 ", line.Message, StringComparison.Ordinal);
        Assert.DoesNotContain(id, line.Message, StringComparison.Ordinal);
        Assert.DoesNotContain("SECRET", line.Message, StringComparison.Ordinal);
        Assert.DoesNotContain(Logs.Entries, e => e.Message.Contains("SECRET", StringComparison.Ordinal));
    }
}
