using System.Diagnostics;
using System.Net.Sockets;
using System.Text;

namespace Projects.Tests;

public sealed class ShutdownTests
{
    private static CancellationToken Token => TestContext.Current.CancellationToken;

    private static async Task<bool> AcceptsAsync(int port)
    {
        try
        {
            using var client = new TcpClient();
            await client.ConnectAsync("127.0.0.1", port, Token);
            return true;
        }
        catch (SocketException)
        {
            return false;
        }
    }

    [Fact]
    public async Task InFlightRequestsFinishNewConnectionsAreRefusedAndTheStoreClosesLast()
    {
        await using var upstream = await TestUpstream.StartAsync();
        var entered = new TaskCompletionSource();
        var release = new TaskCompletionSource();
        upstream.Respond(async context =>
        {
            entered.TrySetResult();
            await release.Task;
            await TestUpstream.Answer(200, "{\"rate\":2}")(context);
        });
        var running = await RunningApp.StartAsync(upstream.Url, "--Server:ShutdownTimeout=00:00:05");
        var store = running.Service<ProjectStore>();
        using var api = running.Api();
        var id = await api.CreateAsync(Tokens.A, "Apollo", 100);

        using var socket = new TcpClient();
        await socket.ConnectAsync("127.0.0.1", running.Port, Token);
        await socket.GetStream().WriteAsync(Encoding.ASCII.GetBytes(
            $"GET /projects/{id}/budget?currency=EUR HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer {Tokens.A}\r\n\r\n"), Token);
        await entered.Task.WaitAsync(TimeSpan.FromSeconds(5), Token);

        var stopping = running.App.StopAsync(Token);
        await Task.Delay(300, Token);
        Assert.False(stopping.IsCompleted);
        Assert.False(await AcceptsAsync(running.Port), "new connections during the drain");
        Assert.False(store.IsClosed, "store closed while a request was in flight");

        release.SetResult();
        var buffer = new byte[4096];
        var n = await socket.GetStream().ReadAsync(buffer, Token);
        var response = Encoding.ASCII.GetString(buffer, 0, n);
        Assert.StartsWith("HTTP/1.1 200", response, StringComparison.Ordinal);
        // Kestrel tells the client it will close the connection.
        Assert.Contains("Connection: close", response, StringComparison.Ordinal);
        Assert.Contains("\"amountMinor\":200", response, StringComparison.Ordinal);
        await stopping.WaitAsync(TimeSpan.FromSeconds(5), Token);
        // Singletons are disposed with the host, after the server has stopped
        // (app.Run disposes the host when it returns).
        Assert.False(store.IsClosed);
        await running.App.DisposeAsync();
        Assert.True(store.IsClosed);
    }

    [Fact]
    public async Task RequestsStillRunningWhenTheShutdownTimeoutEndsAreAborted()
    {
        await using var upstream = await TestUpstream.StartAsync();
        var entered = new TaskCompletionSource();
        var upstreamCancelled = new TaskCompletionSource();
        upstream.Respond(async context =>
        {
            entered.TrySetResult();
            try { await Task.Delay(Timeout.Infinite, context.RequestAborted); }
            catch (OperationCanceledException) { upstreamCancelled.TrySetResult(); }
        });
        var running = await RunningApp.StartAsync(upstream.Url, "--Server:ShutdownTimeout=00:00:00.500", "--Service:UpstreamTimeout=00:00:10");
        using var api = running.Api();
        var id = await api.CreateAsync(Tokens.A, "Apollo", 100);
        var stuck = Task.Run(async () =>
        {
            try { return (await api.GetAsync($"/projects/{id}/budget?currency=EUR", "token", Tokens.A)).Code; }
            catch (HttpRequestException) { return -1; }
        }, Token);
        await entered.Task.WaitAsync(TimeSpan.FromSeconds(5), Token);
        var watch = Stopwatch.StartNew();
        await running.App.StopAsync(Token);
        Assert.InRange(watch.Elapsed, TimeSpan.FromMilliseconds(400), TimeSpan.FromSeconds(3));
        // Kestrel aborts the connection; RequestAborted cancels the upstream call.
        await upstreamCancelled.Task.WaitAsync(TimeSpan.FromSeconds(3), Token);
        Assert.NotEqual(200, await stuck.WaitAsync(TimeSpan.FromSeconds(5), Token));
        await running.App.DisposeAsync();
    }
}
