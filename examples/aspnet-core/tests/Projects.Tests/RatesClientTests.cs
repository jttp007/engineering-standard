using System.Collections.Concurrent;
using System.Diagnostics;
using System.Net;
using System.Net.Sockets;
using Microsoft.Extensions.Options;

namespace Projects.Tests;

/// <summary>The outbound client on its own, against a local upstream.</summary>
public sealed class RatesClientTests : IAsyncLifetime
{
    private static readonly TimeSpan Deadline = TimeSpan.FromMilliseconds(300);
    private TestUpstream upstream = null!;
    private readonly ConcurrentQueue<string> seen = new();

    public async ValueTask InitializeAsync() => upstream = await TestUpstream.StartAsync();

    public async ValueTask DisposeAsync() => await upstream.DisposeAsync();

    private static RatesClient ClientFor(string url, TimeSpan? timeout = null) =>
        new(new HttpClient(RatesClient.CreateHandler(TimeSpan.FromSeconds(1))) { BaseAddress = new Uri(url), Timeout = Timeout.InfiniteTimeSpan },
            Options.Create(new ServiceOptions { UpstreamTimeout = timeout ?? Deadline }));

    private RatesClient Client() => ClientFor(upstream.Url);

    private void Record(RequestDelegate next) => upstream.Respond(context =>
    {
        seen.Enqueue($"{context.Request.Method} {context.Request.Path}{context.Request.QueryString} {context.Request.Headers.Accept}");
        return next(context);
    });

    private static CancellationToken Ct => TestContext.Current.CancellationToken;

    [Fact]
    public async Task AsksForTheCurrencyPathAsJson()
    {
        Record(TestUpstream.Answer(200, """{"rate":1.25}"""));
        Assert.Equal(1.25, await Client().RateAsync("GBP", Ct));
        Assert.Equal("GET /rates/GBP application/json", Assert.Single(seen));
    }

    [Theory]
    [InlineData("eur")]
    [InlineData("EURO")]
    [InlineData("EU")]
    [InlineData("../")]
    [InlineData("E/R")]
    [InlineData("EUR?x")]
    public async Task OnlyThreeUppercaseLettersAreSent(string currency)
    {
        Record(TestUpstream.Answer(200, """{"rate":1}"""));
        await Assert.ThrowsAsync<ArgumentException>(() => Client().RateAsync(currency, Ct));
        Assert.Empty(seen);
    }

    [Theory]
    [InlineData(201)]
    [InlineData(204)]
    [InlineData(304)]
    [InlineData(404)]
    [InlineData(429)]
    [InlineData(500)]
    [InlineData(503)]
    public async Task OnlyA200IsAnAnswer(int status)
    {
        upstream.Respond(TestUpstream.Answer(status, """{"rate":1}"""));
        var error = await Assert.ThrowsAsync<UpstreamException>(() => Client().RateAsync("EUR", Ct));
        Assert.Equal($"upstream answered {status}", error.Message);
    }

    [Theory]
    [InlineData("""{"rate":"1.5"}""")]
    [InlineData("""{"rate":0}""")]
    [InlineData("""{"rate":-1}""")]
    [InlineData("""{"rate":1000000.5}""")]
    [InlineData("""{"rate":null}""")]
    [InlineData("""{"Rate":1}""")]
    [InlineData("""[1]""")]
    [InlineData("""{"rate":1""")]
    [InlineData("")]
    [InlineData("<html>")]
    public async Task AnAnswerOutsideTheContractIsAnError(string body)
    {
        upstream.Respond(TestUpstream.Answer(200, body));
        var error = await Assert.ThrowsAsync<UpstreamException>(() => Client().RateAsync("EUR", Ct));
        Assert.Equal("upstream response did not match the contract", error.Message);
    }

    [Fact]
    public async Task TheLargestAllowedRateIsAccepted()
    {
        upstream.Respond(TestUpstream.Answer(200, """{"rate":1000000}"""));
        Assert.Equal(1_000_000, await Client().RateAsync("EUR", Ct));
    }

    private static string Padded(int length)
    {
        const string json = """{"rate":2}""";
        return json[..^1] + new string(' ', length - json.Length) + "}";
    }

    [Fact]
    public async Task TheSizeCapIsExact()
    {
        upstream.Respond(TestUpstream.Answer(200, Padded(RatesClient.MaxResponseBytes)));
        Assert.Equal(2, await Client().RateAsync("EUR", Ct));

        upstream.Respond(TestUpstream.Answer(200, Padded(RatesClient.MaxResponseBytes + 1)));
        var error = await Assert.ThrowsAsync<UpstreamException>(() => Client().RateAsync("EUR", Ct));
        Assert.Equal("upstream response too large", error.Message);
    }

    [Fact]
    public async Task ACompressedAnswerIsNotInflated()
    {
        // No Accept-Encoding is sent, so a compressed body is outside the
        // contract; inflating it would let a small reply pass the size cap.
        var compressed = new MemoryStream();
        using (var gzip = new System.IO.Compression.GZipStream(compressed, System.IO.Compression.CompressionLevel.Optimal, leaveOpen: true))
        {
            gzip.Write("{\"rate\":2}"u8);
        }
        upstream.Respond(async context =>
        {
            Assert.Equal("", context.Request.Headers.AcceptEncoding.ToString());
            context.Response.ContentType = "application/json";
            context.Response.Headers.ContentEncoding = "gzip";
            await context.Response.Body.WriteAsync(compressed.ToArray());
        });
        var error = await Assert.ThrowsAsync<UpstreamException>(() => Client().RateAsync("EUR", Ct));
        Assert.Equal("upstream response did not match the contract", error.Message);
    }

    [Fact]
    public async Task AnEndlessBodyStopsAtTheCap()
    {
        var written = 0L;
        upstream.Respond(async context =>
        {
            context.Response.ContentType = "application/json";
            var chunk = new byte[4096];
            Array.Fill(chunk, (byte)' ');
            while (!context.RequestAborted.IsCancellationRequested && written < 100_000_000)
            {
                await context.Response.Body.WriteAsync(chunk, context.RequestAborted);
                Interlocked.Add(ref written, chunk.Length);
            }
        });
        var error = await Assert.ThrowsAsync<UpstreamException>(() => Client().RateAsync("EUR", Ct));
        Assert.Equal("upstream response too large", error.Message);
        Assert.True(Interlocked.Read(ref written) < 10_000_000, $"{written} bytes written");
    }

    private static RequestDelegate Hang(TaskCompletionSource cancelled, bool sendHeaders) => async context =>
    {
        context.RequestAborted.Register(() => cancelled.TrySetResult());
        if (sendHeaders)
        {
            context.Response.ContentType = "application/json";
            await context.Response.WriteAsync("""{"rate":""");
            await context.Response.Body.FlushAsync();
        }
        await Task.Delay(Timeout.Infinite, context.RequestAborted).ContinueWith(_ => { }, TaskScheduler.Default);
    };

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task OneDeadlineCoversHeadersAndBody(bool sendHeaders)
    {
        var cancelled = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        upstream.Respond(Hang(cancelled, sendHeaders));
        // The caller would wait 10 seconds: the client's own deadline must end it.
        using var caller = CancellationTokenSource.CreateLinkedTokenSource(Ct);
        caller.CancelAfter(TimeSpan.FromSeconds(10));
        var clock = Stopwatch.StartNew();
        await Assert.ThrowsAsync<UpstreamTimeoutException>(() => Client().RateAsync("EUR", caller.Token));
        Assert.InRange(clock.Elapsed, Deadline - TimeSpan.FromMilliseconds(20), TimeSpan.FromSeconds(2));
        await cancelled.Task.WaitAsync(TimeSpan.FromSeconds(5), Ct);
    }

    [Fact]
    public async Task TheCallersCancellationPassesThroughAsCancellation()
    {
        var cancelled = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        upstream.Respond(Hang(cancelled, sendHeaders: false));
        using var caller = new CancellationTokenSource(TimeSpan.FromMilliseconds(100));
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => ClientFor(upstream.Url, TimeSpan.FromSeconds(10)).RateAsync("EUR", caller.Token));
        await cancelled.Task.WaitAsync(TimeSpan.FromSeconds(5), Ct);
    }

    [Fact]
    public async Task AnUnreachableUpstreamIsAnErrorNotATimeout()
    {
        var listener = new TcpListener(IPAddress.Loopback, 0);
        listener.Start();
        var port = ((IPEndPoint)listener.LocalEndpoint).Port;
        listener.Stop();
        var clock = Stopwatch.StartNew();
        var error = await Assert.ThrowsAsync<UpstreamException>(() => ClientFor($"http://127.0.0.1:{port}/").RateAsync("EUR", Ct));
        Assert.Equal("upstream request failed", error.Message);
        Assert.IsType<HttpRequestException>(error.InnerException);
        Assert.True(clock.Elapsed < TimeSpan.FromSeconds(2), clock.Elapsed.ToString());
    }

    [Fact]
    public async Task RedirectsAreNotFollowed()
    {
        Record(async context =>
        {
            if (context.Request.Path == "/rates/EUR")
            {
                context.Response.Redirect("/elsewhere");
                return;
            }
            await TestUpstream.Answer(200, """{"rate":9}""")(context);
        });
        var error = await Assert.ThrowsAsync<UpstreamException>(() => Client().RateAsync("EUR", Ct));
        Assert.Equal("upstream answered 302", error.Message);
        Assert.Equal("GET /rates/EUR application/json", Assert.Single(seen));
    }
}
