namespace Projects.Tests;

/// <summary>An unexpected exception inside an endpoint.</summary>
public class FailureTests
{
    [Fact]
    public async Task AnUnhandledExceptionIsABare500AndTheDetailGoesOnlyToTheLog()
    {
        await using var upstream = await TestUpstream.StartAsync();
        await using var running = await RunningApp.StartAsync(upstream.Url);
        using var api = running.Api();
        var id = await api.CreateAsync(Tokens.A, "p", 1);
        running.Service<ProjectStore>().Dispose();

        var response = await api.GetAsync($"/projects/{id}", "token", Tokens.A, "X-Request-Id", "failure-1");
        var problem = response.Problem(500);
        Assert.Equal("failure-1", (string)problem["requestId"]!);
        Assert.DoesNotContain("closed", response.Body);
        Assert.DoesNotContain("Exception", response.Body);
        Assert.DoesNotContain("traceId", response.Body);
        Assert.Equal("failure-1", response.Header("X-Request-Id"));
        Assert.Equal("default-src 'none'; frame-ancestors 'none'", response.Header("Content-Security-Policy"));
        Assert.Equal("no-store", response.Header("Cache-Control"));

        var error = Assert.Single(running.Logs.Entries, e => e.Level == LogLevel.Error);
        Assert.IsType<StoreClosedException>(error.Exception);
        Assert.Equal("failure-1", error.RequestId);
        var access = await running.Logs.WaitForAsync("request GET /projects/{id} 500");
        Assert.Equal("failure-1", Assert.Single(access).RequestId);
    }
}
