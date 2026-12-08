using System.Diagnostics;
using System.Net.Sockets;
using System.Text;
using Microsoft.AspNetCore.Server.Kestrel.Core;
using Microsoft.Extensions.Options;

namespace Projects.Tests;

/// <summary>Kestrel's limits on raw sockets, with short timeouts.</summary>
public sealed class ServerLimitsFixture : IAsyncLifetime
{
    public RunningApp Running { get; private set; } = null!;

    public async ValueTask InitializeAsync() => Running = await RunningApp.StartAsync("http://127.0.0.1:9/",
        "--Kestrel:Limits:RequestHeadersTimeout=00:00:01",
        "--Kestrel:Limits:KeepAliveTimeout=00:00:01",
        "--Kestrel:Limits:MaxRequestHeadersTotalSize=4096",
        "--Server:MinRequestBodyBytesPerSecond=100",
        "--Server:MinRequestBodyGracePeriod=00:00:01.100");

    public ValueTask DisposeAsync() => Running.DisposeAsync();
}

public sealed class ServerLimitsTests(ServerLimitsFixture fixture) : IClassFixture<ServerLimitsFixture>
{
    private static CancellationToken Token => TestContext.Current.CancellationToken;

    private async Task<TcpClient> ConnectAsync()
    {
        var client = new TcpClient();
        await client.ConnectAsync("127.0.0.1", fixture.Running.Port, Token);
        return client;
    }

    private static Task WriteAsync(TcpClient client, string text) => client.GetStream().WriteAsync(Encoding.ASCII.GetBytes(text), Token).AsTask();

    /// <summary>Reads until the server closes the connection, up to <paramref name="limit"/>.</summary>
    private static async Task<(string Received, TimeSpan Took)> ReadUntilClosedAsync(TcpClient client, TimeSpan limit)
    {
        var watch = Stopwatch.StartNew();
        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(Token);
        timeout.CancelAfter(limit);
        var received = new MemoryStream();
        var buffer = new byte[4096];
        try
        {
            int n;
            while ((n = await client.GetStream().ReadAsync(buffer, timeout.Token)) > 0)
            {
                received.Write(buffer, 0, n);
            }
        }
        catch (IOException)
        {
            // reset by the server: also closed
        }
        return (Encoding.ASCII.GetString(received.ToArray()), watch.Elapsed);
    }

    [Fact]
    public void TheConfiguredLimitsReachKestrel()
    {
        var limits = fixture.Running.Service<IOptions<KestrelServerOptions>>().Value.Limits;
        Assert.Equal(TimeSpan.FromSeconds(1), limits.RequestHeadersTimeout);
        Assert.Equal(TimeSpan.FromSeconds(1), limits.KeepAliveTimeout);
        Assert.Equal(4096, limits.MaxRequestHeadersTotalSize);
        Assert.Equal(100, limits.MinRequestBodyDataRate!.BytesPerSecond);
    }

    [Fact]
    public async Task AConnectionThatSendsNothingIsClosed()
    {
        using var client = await ConnectAsync();
        var (received, took) = await ReadUntilClosedAsync(client, TimeSpan.FromSeconds(6));
        Assert.Equal("", received);
        // Kestrel checks its timeouts on a one-second heartbeat and allows one
        // interval of slack, so a 1-second timeout closes after 2 to 3 seconds.
        Assert.InRange(took, TimeSpan.FromMilliseconds(900), TimeSpan.FromSeconds(4.5));
    }

    /// <summary>
    /// RequestHeadersTimeout covers all the headers, not each read: unlike
    /// Tomcat's connection-timeout, it cuts off a client that keeps sending.
    /// Kestrel's own 408 does not pass through the application, so it has no
    /// security headers.
    /// </summary>
    [Fact]
    public async Task ASlowlorisClientIsCutOffByTheTotalHeaderTimeout()
    {
        using var client = await ConnectAsync();
        await WriteAsync(client, "GET /livez HTTP/1.1\r\nHost: x\r\n");
        var watch = Stopwatch.StartNew();
        var closed = false;
        for (int i = 0; i < 30 && !closed; i++)
        {
            await Task.Delay(200, Token);
            try { await WriteAsync(client, $"X-Slow-{i}: 1\r\n"); }
            catch (IOException) { closed = true; }
            if (client.Client.Poll(0, SelectMode.SelectRead)) closed = true;
        }
        var took = watch.Elapsed;
        var (received, _) = await ReadUntilClosedAsync(client, TimeSpan.FromSeconds(3));
        Assert.True(closed, "still open after 6 seconds of header lines");
        Assert.StartsWith("HTTP/1.1 408", received, StringComparison.Ordinal);
        Assert.DoesNotContain("Content-Security-Policy", received, StringComparison.Ordinal);
        Assert.InRange(took, TimeSpan.FromMilliseconds(900), TimeSpan.FromSeconds(4.5));
    }

    [Fact]
    public async Task OversizedHeadersAre431()
    {
        using var client = await ConnectAsync();
        await WriteAsync(client, $"GET /livez HTTP/1.1\r\nHost: x\r\nX-Big: {new string('a', 5000)}\r\n\r\n");
        var (received, _) = await ReadUntilClosedAsync(client, TimeSpan.FromSeconds(3));
        Assert.StartsWith("HTTP/1.1 431", received, StringComparison.Ordinal);
    }

    [Fact]
    public async Task AnIdleKeepAliveConnectionIsClosed()
    {
        using var client = await ConnectAsync();
        await WriteAsync(client, "GET /livez HTTP/1.1\r\nHost: x\r\n\r\n");
        // The response is chunked: read through the last chunk, which may
        // arrive in a separate packet.
        var buffer = new byte[4096];
        var response = "";
        while (!response.EndsWith("\r\n0\r\n\r\n", StringComparison.Ordinal))
        {
            var n = await client.GetStream().ReadAsync(buffer, Token);
            Assert.True(n > 0, response);
            response += Encoding.ASCII.GetString(buffer, 0, n);
        }
        Assert.StartsWith("HTTP/1.1 200", response, StringComparison.Ordinal);
        var (received, took) = await ReadUntilClosedAsync(client, TimeSpan.FromSeconds(6));
        Assert.Equal("", received);
        Assert.InRange(took, TimeSpan.FromMilliseconds(900), TimeSpan.FromSeconds(4.5));
    }

    [Fact]
    public async Task ABodyThatArrivesTooSlowlyEndsTheRequest()
    {
        using var client = await ConnectAsync();
        await WriteAsync(client, "POST /projects HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer " + Tokens.A
            + "\r\nContent-Type: application/json\r\nContent-Length: 1000\r\n\r\n{\"name\":");
        var (received, took) = await ReadUntilClosedAsync(client, TimeSpan.FromSeconds(6));
        // The read fails with Kestrel's 408, which the endpoint turns into a
        // problem, so this one carries the security headers.
        Assert.StartsWith("HTTP/1.1 408", received, StringComparison.Ordinal);
        Assert.Contains("application/problem+json", received, StringComparison.Ordinal);
        Assert.Contains("Content-Security-Policy", received, StringComparison.Ordinal);
        Assert.InRange(took, TimeSpan.FromMilliseconds(900), TimeSpan.FromSeconds(4.5));
    }
}
