using System.Text.RegularExpressions;
using Microsoft.Extensions.Options;

namespace Projects;

/// <summary>Bound from the "Service" section (environment: Service__RatesUrl and so on).</summary>
public sealed class ServiceOptions
{
    public const string Section = "Service";

    public Uri? RatesUrl { get; set; }
    public string[] ApiTokens { get; set; } = [];
    public TimeSpan UpstreamTimeout { get; set; } = TimeSpan.FromSeconds(2);
    public int BodyLimitBytes { get; set; } = 16 * 1024;
}

/// <summary>
/// Checked at startup (ValidateOnStart). The messages name the setting and
/// never include its value: a raw token pasted where a digest belongs, or a
/// URL with a password, stays out of the logs.
/// </summary>
public sealed partial class ServiceOptionsValidator : IValidateOptions<ServiceOptions>
{
    [GeneratedRegex("^[a-z0-9-]{1,40}:[a-z0-9-]{1,40}:[0-9a-f]{64}$")]
    private static partial Regex TokenEntry();

    public ValidateOptionsResult Validate(string? name, ServiceOptions options)
    {
        var failures = new List<string>();
        if (!RatesUrlAllowed(options.RatesUrl))
        {
            failures.Add("Service:RatesUrl must use https (http only for loopback) and carry no credentials, query, or fragment.");
        }
        if (options.ApiTokens.Length is < 1 or > 1000 || !options.ApiTokens.All(t => t is not null && TokenEntry().IsMatch(t)))
        {
            failures.Add("Service:ApiTokens must hold 1 to 1000 entries of the form tenant:user:sha256-hex.");
        }
        if (options.UpstreamTimeout < TimeSpan.FromMilliseconds(50) || options.UpstreamTimeout > TimeSpan.FromSeconds(30))
        {
            failures.Add("Service:UpstreamTimeout must be between 50 ms and 30 s.");
        }
        if (options.BodyLimitBytes is < 1 or > 1_048_576)
        {
            failures.Add("Service:BodyLimitBytes must be between 1 and 1048576.");
        }
        return failures.Count == 0 ? ValidateOptionsResult.Success : ValidateOptionsResult.Fail(failures);
    }

    private static bool RatesUrlAllowed(Uri? url)
    {
        if (url is null || !url.IsAbsoluteUri || url.UserInfo.Length > 0 || url.Query.Length > 0 || url.Fragment.Length > 0)
        {
            return false;
        }
        return url.Scheme switch
        {
            "https" => true,
            "http" => url.IsLoopback,
            _ => false,
        };
    }
}
