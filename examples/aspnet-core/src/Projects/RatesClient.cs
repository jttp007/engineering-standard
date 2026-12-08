using System.Net;
using System.Text.Json;
using System.Text.RegularExpressions;
using Microsoft.Extensions.Options;

namespace Projects;

public class UpstreamException(string message, Exception? inner = null) : Exception(message, inner);

public sealed class UpstreamTimeoutException(Exception? inner = null) : UpstreamException("upstream did not answer in time", inner);

/// <summary>
/// Calls the exchange-rate service with one deadline for the whole call,
/// linked to the caller's token (the request's RequestAborted), no
/// redirects, a response size cap, and a check of the response.
/// </summary>
public sealed partial class RatesClient(HttpClient http, IOptions<ServiceOptions> options)
{
    public const int MaxResponseBytes = 16 * 1024;

    [GeneratedRegex("^[A-Z]{3}$")]
    private static partial Regex CurrencyCode();

    /// <summary>The handler every RatesClient uses: no redirects, bounded connections.</summary>
    public static SocketsHttpHandler CreateHandler(TimeSpan connectTimeout) => new()
    {
        AllowAutoRedirect = false,
        ConnectTimeout = connectTimeout,
        MaxConnectionsPerServer = 64,
        PooledConnectionLifetime = TimeSpan.FromMinutes(5),
        AutomaticDecompression = DecompressionMethods.None,
    };

    public async Task<double> RateAsync(string currency, CancellationToken cancellationToken)
    {
        if (!CurrencyCode().IsMatch(currency))
        {
            throw new ArgumentException("invalid currency code", nameof(currency));
        }
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        deadline.CancelAfter(options.Value.UpstreamTimeout);
        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Get, $"rates/{currency}");
            request.Headers.Accept.ParseAdd("application/json");
            using var response = await http.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, deadline.Token);
            if (response.StatusCode != HttpStatusCode.OK)
            {
                throw new UpstreamException($"upstream answered {(int)response.StatusCode}");
            }
            var body = await ReadAtMostAsync(response.Content, MaxResponseBytes + 1, deadline.Token);
            if (body.Length > MaxResponseBytes)
            {
                throw new UpstreamException("upstream response too large");
            }
            return Parse(body);
        }
        catch (OperationCanceledException e) when (!cancellationToken.IsCancellationRequested)
        {
            // Our deadline, not the caller: the caller's cancellation passes through.
            throw new UpstreamTimeoutException(e);
        }
        catch (HttpRequestException e)
        {
            throw new UpstreamException("upstream request failed", e);
        }
    }

    private static async Task<byte[]> ReadAtMostAsync(HttpContent content, int limit, CancellationToken token)
    {
        await using var stream = await content.ReadAsStreamAsync(token);
        var buffer = new byte[limit];
        int total = 0, read;
        while (total < limit && (read = await stream.ReadAsync(buffer.AsMemory(total, limit - total), token)) > 0)
        {
            total += read;
        }
        return buffer[..total];
    }

    private static double Parse(byte[] body)
    {
        try
        {
            using var document = JsonDocument.Parse(body);
            if (document.RootElement.ValueKind == JsonValueKind.Object
                && document.RootElement.TryGetProperty("rate", out var rate)
                && rate.ValueKind == JsonValueKind.Number
                && rate.TryGetDouble(out var value)
                && value > 0 && value <= 1_000_000)
            {
                return value;
            }
        }
        catch (JsonException)
        {
            // fall through
        }
        throw new UpstreamException("upstream response did not match the contract");
    }
}
