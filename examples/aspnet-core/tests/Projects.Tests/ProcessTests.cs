using System.Collections.Concurrent;
using System.Diagnostics;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Projects.Tests;

/// <summary>The application as a child process, stopped with SIGTERM.</summary>
public sealed partial class ProcessTests
{
    private static CancellationToken Token => TestContext.Current.CancellationToken;

    [GeneratedRegex(@"Now listening on: http://127\.0\.0\.1:(\d+)")]
    private static partial Regex Listening();

    private sealed class Child : IDisposable
    {
        public required Process Process { get; init; }
        public ConcurrentQueue<string> Lines { get; } = new();
        public TaskCompletionSource<int> Port { get; } = new(TaskCreationOptions.RunContinuationsAsynchronously);

        public string Output => string.Join("\n", Lines);

        public void Dispose()
        {
            if (!Process.HasExited) Process.Kill();
            Process.Dispose();
        }
    }

    private static Child Start(Dictionary<string, string> environment)
    {
        var start = new ProcessStartInfo("dotnet", [Path.Combine(AppContext.BaseDirectory, "Projects.dll")])
        {
            RedirectStandardOutput = true,
            RedirectStandardError = true,
            WorkingDirectory = AppContext.BaseDirectory,
        };
        start.Environment["ASPNETCORE_URLS"] = "http://127.0.0.1:0";
        start.Environment.Remove("ASPNETCORE_ENVIRONMENT");
        start.Environment.Remove("DOTNET_ENVIRONMENT");
        foreach (var (key, value) in environment) start.Environment[key] = value;
        var child = new Child { Process = Process.Start(start)! };
        void Read(string? line)
        {
            if (line is null) return;
            child.Lines.Enqueue(line);
            if (Listening().Match(line) is { Success: true } match) child.Port.TrySetResult(int.Parse(match.Groups[1].Value));
        }
        child.Process.OutputDataReceived += (_, e) => Read(e.Data);
        child.Process.ErrorDataReceived += (_, e) => Read(e.Data);
        child.Process.BeginOutputReadLine();
        child.Process.BeginErrorReadLine();
        return child;
    }

    private static async Task SignalAsync(Process process, string signal)
    {
        using var kill = Process.Start("kill", [$"-{signal}", process.Id.ToString(System.Globalization.CultureInfo.InvariantCulture)])!;
        await kill.WaitForExitAsync(Token);
    }

    [Fact]
    public async Task SigtermFinishesTheInFlightRequestAndExitsWithCode0()
    {
        await using var upstream = await TestUpstream.StartAsync();
        var entered = new TaskCompletionSource();
        upstream.Respond(async context =>
        {
            entered.TrySetResult();
            await Task.Delay(500);
            await TestUpstream.Answer(200, "{\"rate\":2}")(context);
        });
        var environment = new Dictionary<string, string> { ["Service__RatesUrl"] = upstream.Url };
        foreach (var (entry, i) in Tokens.Entries().Select((e, i) => (e, i))) environment[$"Service__ApiTokens__{i}"] = entry;
        environment["Server__ReadinessDrainDelay"] = "00:00:00.200";
        using var child = Start(environment);
        var port = await child.Port.Task.WaitAsync(TimeSpan.FromSeconds(30), Token);
        using var api = new Api($"http://127.0.0.1:{port}");
        var id = await api.CreateAsync(Tokens.A, "Apollo", 100);

        var inFlight = api.GetAsync($"/projects/{id}/budget?currency=EUR", "token", Tokens.A);
        await entered.Task.WaitAsync(TimeSpan.FromSeconds(5), Token);
        await SignalAsync(child.Process, "TERM");

        var response = await inFlight;
        Assert.Equal(200, response.Code);
        Assert.Equal(200, (long)response.Json()["amountMinor"]!);
        await child.Process.WaitForExitAsync(Token).WaitAsync(TimeSpan.FromSeconds(15), Token);
        Assert.Equal(0, child.Process.ExitCode);
        // Structured JSON lines, and the host's shutdown message after the request.
        var messages = child.Lines.Where(l => l.StartsWith('{')).Select(l => JsonDocument.Parse(l).RootElement.GetProperty("Message").GetString()!).ToList();
        var shuttingDown = messages.FindIndex(m => m.Contains("Application is shutting down", StringComparison.Ordinal));
        Assert.True(shuttingDown >= 0, child.Output);
        Assert.Contains(messages.Skip(shuttingDown), m => m.StartsWith("request GET /projects/{id}/budget 200", StringComparison.Ordinal));
    }

    [Fact]
    public async Task InvalidConfigurationStopsStartupNamingTheSettingsButNotTheirValues()
    {
        using var child = Start(new Dictionary<string, string>
        {
            ["Service__RatesUrl"] = "https://user:SECRET-PASSWORD@rates.example/",
            ["Service__ApiTokens__0"] = "SECRET-TOKEN-VALUE",
        });
        await child.Process.WaitForExitAsync(Token).WaitAsync(TimeSpan.FromSeconds(30), Token);
        Assert.NotEqual(0, child.Process.ExitCode);
        Assert.False(child.Port.Task.IsCompleted, "the server started");
        Assert.Contains("Service:RatesUrl", child.Output, StringComparison.Ordinal);
        Assert.Contains("Service:ApiTokens", child.Output, StringComparison.Ordinal);
        Assert.DoesNotContain("SECRET", child.Output, StringComparison.Ordinal);
    }
}
