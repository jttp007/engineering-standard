using System.Collections.Concurrent;
using System.Net;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Hosting.Server;
using Microsoft.AspNetCore.Hosting.Server.Features;

namespace Projects.Tests;

/// <summary>Tokens and the configuration entries that store their digests.</summary>
public static class Tokens
{
    public const string A = "token-a-0123456789abcdef";
    public const string A2 = "token-a2-0123456789abcdef";
    public const string B = "token-b-0123456789abcdef";

    public static string[] Entries() =>
    [
        $"tenant-a:alice:{TokenTable.Digest(A)}",
        $"tenant-a:anna:{TokenTable.Digest(A2)}",
        $"tenant-b:bob:{TokenTable.Digest(B)}",
    ];

    public static IEnumerable<string> Args() =>
        Entries().Select((entry, i) => $"--Service:ApiTokens:{i}={entry}");
}

public sealed record LogEntry(LogLevel Level, string Category, string Message, string? RequestId, Exception? Exception);

/// <summary>Records every log entry, with the request ID from the scope.</summary>
public sealed class CapturedLogs : ILoggerProvider
{
    public ConcurrentQueue<LogEntry> Entries { get; } = new();

    public ILogger CreateLogger(string categoryName) => new Logger(this, categoryName);

    public void Dispose() { }

    public IReadOnlyList<LogEntry> Matching(string text) => Entries.Where(e => e.Message.Contains(text, StringComparison.Ordinal)).ToList();

    public async Task<IReadOnlyList<LogEntry>> WaitForAsync(string text, TimeSpan? timeout = null)
    {
        var deadline = DateTime.UtcNow + (timeout ?? TimeSpan.FromSeconds(5));
        while (DateTime.UtcNow < deadline)
        {
            var found = Matching(text);
            if (found.Count > 0) return found;
            await Task.Delay(20);
        }
        throw new TimeoutException($"no log entry containing '{text}'");
    }

    /// <summary>Waits for one entry that matches; the log may be shared with other tests.</summary>
    public async Task<LogEntry> WaitForAsync(Func<LogEntry, bool> match, TimeSpan? timeout = null)
    {
        var deadline = DateTime.UtcNow + (timeout ?? TimeSpan.FromSeconds(5));
        while (DateTime.UtcNow < deadline)
        {
            var found = Entries.Where(match).ToList();
            if (found.Count > 0) return Assert.Single(found);
            await Task.Delay(20);
        }
        throw new TimeoutException("no matching log entry");
    }

    private sealed class Logger(CapturedLogs owner, string category) : ILogger
    {
        private static readonly AsyncLocal<string?> RequestId = new();

        public IDisposable? BeginScope<TState>(TState state) where TState : notnull
        {
            var previous = RequestId.Value;
            if (state is IEnumerable<KeyValuePair<string, object>> pairs && pairs.FirstOrDefault(p => p.Key == "requestId").Value is string id)
            {
                RequestId.Value = id;
            }
            return new Restore(previous);
        }

        public bool IsEnabled(LogLevel logLevel) => true;

        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception, Func<TState, Exception?, string> formatter) =>
            owner.Entries.Enqueue(new LogEntry(logLevel, category, formatter(state, exception), RequestId.Value, exception));

        private sealed class Restore(string? previous) : IDisposable
        {
            public void Dispose() => RequestId.Value = previous;
        }
    }
}

/// <summary>A local stand-in for the exchange-rate service, with a swappable handler.</summary>
public sealed class TestUpstream : IAsyncDisposable
{
    private readonly WebApplication app;
    private volatile RequestDelegate handler = Answer(200, "{\"rate\":0.5}");

    private TestUpstream(WebApplication app) => this.app = app;

    public static async Task<TestUpstream> StartAsync()
    {
        var builder = WebApplication.CreateSlimBuilder();
        builder.WebHost.UseUrls("http://127.0.0.1:0");
        builder.Logging.ClearProviders();
        var app = builder.Build();
        var upstream = new TestUpstream(app);
        app.Run(context => upstream.handler(context));
        await app.StartAsync();
        return upstream;
    }

    public string Url => app.Services.GetRequiredService<IServer>().Features.Get<IServerAddressesFeature>()!.Addresses.First() + "/";

    public void Respond(RequestDelegate next) => handler = next;

    public void Reset() => handler = Answer(200, "{\"rate\":0.5}");

    public static RequestDelegate Answer(int status, string body) => async context =>
    {
        context.Response.StatusCode = status;
        context.Response.ContentType = "application/json";
        await context.Response.WriteAsync(body);
    };

    public async ValueTask DisposeAsync()
    {
        await app.StopAsync(TimeSpan.FromSeconds(1));
        await app.DisposeAsync();
    }
}

public sealed record ApiResponse(HttpStatusCode Status, HttpResponseHeaders Headers, HttpContentHeaders ContentHeaders, string Body)
{
    public int Code => (int)Status;

    public string? Header(string name) =>
        Headers.TryGetValues(name, out var values) || ContentHeaders.TryGetValues(name, out values) ? string.Join(", ", values) : null;

    public JsonNode Json() => JsonNode.Parse(Body)!;

    /// <summary>Asserts a problem-details response with this status and returns it.</summary>
    public JsonObject Problem(int status)
    {
        Assert.True(Code == status, $"expected {status}, got {Code}: {Body}");
        Assert.Equal("application/problem+json", ContentHeaders.ContentType?.MediaType);
        var problem = Json().AsObject();
        Assert.Equal(status, (int)problem["status"]!);
        Assert.False(problem.ContainsKey("detail"), Body);
        return problem;
    }

    public List<string> Pointers() =>
        Json()["errors"]!.AsArray().Select(e => (string)e!["pointer"]!).ToList();
}

/// <summary>An HTTP client for the API under test; headers are name/value pairs.</summary>
public sealed class Api(string baseUrl) : IDisposable
{
    private readonly HttpClient http = new(new SocketsHttpHandler { AllowAutoRedirect = false }) { BaseAddress = new Uri(baseUrl), Timeout = TimeSpan.FromSeconds(20) };

    public Task<ApiResponse> GetAsync(string path, params string[] headers) => SendAsync(HttpMethod.Get, path, null, headers);

    public Task<ApiResponse> PostAsync(string path, string? body, params string[] headers) => SendAsync(HttpMethod.Post, path, body, headers);

    public async Task<ApiResponse> SendAsync(HttpMethod method, string path, string? body, params string[] headers)
    {
        using var request = new HttpRequestMessage(method, path);
        if (body is not null)
        {
            request.Content = new StringContent(body, Encoding.UTF8);
            request.Content.Headers.ContentType = new MediaTypeHeaderValue("application/json");
        }
        for (int i = 0; i < headers.Length; i += 2)
        {
            var (name, value) = (headers[i], headers[i + 1]);
            if (name == "token") { request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", value); continue; }
            if (request.Content is not null && name.StartsWith("Content-", StringComparison.OrdinalIgnoreCase))
            {
                request.Content.Headers.Remove(name);
                request.Content.Headers.TryAddWithoutValidation(name, value);
                continue;
            }
            request.Headers.TryAddWithoutValidation(name, value);
        }
        return await SendAsync(request);
    }

    public async Task<ApiResponse> SendAsync(HttpRequestMessage request)
    {
        using var response = await http.SendAsync(request, TestContext.Current.CancellationToken);
        var body = await response.Content.ReadAsStringAsync(TestContext.Current.CancellationToken);
        return new ApiResponse(response.StatusCode, response.Headers, response.Content.Headers, body);
    }

    public async Task<string> CreateAsync(string token, string name, long budgetCents)
    {
        var response = await PostAsync("/projects", JsonSerializer.Serialize(new { name, budgetCents }), "token", token);
        Assert.True(response.Code == 201, response.Body);
        return (string)response.Json()["id"]!;
    }

    public void Dispose() => http.Dispose();
}

/// <summary>Starts the real application on Kestrel, on a loopback port.</summary>
public sealed class RunningApp : IAsyncDisposable
{
    public required WebApplication App { get; init; }
    public required CapturedLogs Logs { get; init; }
    public required string Url { get; init; }

    public Api Api() => new(Url);

    public T Service<T>() where T : notnull => App.Services.GetRequiredService<T>();

    public static async Task<RunningApp> StartAsync(string ratesUrl, params string[] overrides)
    {
        var logs = new CapturedLogs();
        string[] args =
        [
            "--urls=http://127.0.0.1:0",
            $"--Service:RatesUrl={ratesUrl}",
            .. Tokens.Args(),
            "--Server:ReadinessDrainDelay=00:00:00",
            .. overrides,
        ];
        var app = ProjectsApp.Build(args, builder => builder.Logging.ClearProviders().AddProvider(logs));
        await app.StartAsync(TestContext.Current.CancellationToken);
        var url = app.Services.GetRequiredService<IServer>().Features.Get<IServerAddressesFeature>()!.Addresses.First();
        return new RunningApp { App = app, Logs = logs, Url = url };
    }

    public int Port => new Uri(Url).Port;

    public async ValueTask DisposeAsync()
    {
        await App.StopAsync(TimeSpan.FromSeconds(2));
        await App.DisposeAsync();
    }
}
