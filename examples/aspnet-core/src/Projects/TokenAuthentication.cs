using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.RegularExpressions;
using Microsoft.AspNetCore.Authentication;
using Microsoft.Extensions.Options;

namespace Projects;

/// <summary>Token digests to identities, built once from ServiceOptions.</summary>
public sealed class TokenTable
{
    private readonly Dictionary<string, Identity> byDigest = new(StringComparer.Ordinal);

    public TokenTable(IOptions<ServiceOptions> options)
    {
        foreach (var entry in options.Value.ApiTokens)
        {
            var parts = entry.Split(':');
            byDigest[parts[2]] = new Identity(parts[0], parts[1]);
        }
    }

    public static string Digest(string token) => Convert.ToHexStringLower(SHA256.HashData(Encoding.UTF8.GetBytes(token)));

    /// <summary>Looks the token up by its digest, so no stored secret is compared.</summary>
    public Identity? Find(string token) => byDigest.GetValueOrDefault(Digest(token));
}

/// <summary>
/// Reads "Authorization: Bearer token68". A missing header is anonymous; a
/// malformed or unknown token fails. Challenges and refusals are problem
/// details with a Bearer challenge.
/// </summary>
public sealed partial class TokenAuthenticationHandler(
    IOptionsMonitor<AuthenticationSchemeOptions> options, ILoggerFactory logger, UrlEncoder encoder, TokenTable tokens)
    : AuthenticationHandler<AuthenticationSchemeOptions>(options, logger, encoder)
{
    public const string SchemeName = "ApiToken";

    [GeneratedRegex("^Bearer ([A-Za-z0-9._~+/-]{20,512}=*)$")]
    private static partial Regex BearerHeader();

    protected override Task<AuthenticateResult> HandleAuthenticateAsync()
    {
        var values = Request.Headers.Authorization;
        if (values.Count == 0)
        {
            return Task.FromResult(AuthenticateResult.NoResult());
        }
        var match = values.Count == 1 ? BearerHeader().Match(values[0] ?? "") : Match.Empty;
        var identity = match.Success ? tokens.Find(match.Groups[1].Value) : null;
        if (identity is null)
        {
            return Task.FromResult(AuthenticateResult.Fail("invalid bearer credentials"));
        }
        var principal = new ClaimsPrincipal(new ClaimsIdentity(
            [new Claim("tenant", identity.TenantId), new Claim(ClaimTypes.NameIdentifier, identity.UserId)], SchemeName));
        return Task.FromResult(AuthenticateResult.Success(new AuthenticationTicket(principal, SchemeName)));
    }

    protected override async Task HandleChallengeAsync(AuthenticationProperties properties)
    {
        Response.Headers.WWWAuthenticate = "Bearer realm=\"api\"";
        await Problems.Of(StatusCodes.Status401Unauthorized).ExecuteAsync(Context);
    }

    public static Identity IdentityOf(ClaimsPrincipal user) =>
        new(user.FindFirstValue("tenant")!, user.FindFirstValue(ClaimTypes.NameIdentifier)!);
}
