using System.Text;
using Microsoft.AspNetCore.Http.HttpResults;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.Primitives;

namespace Projects.Tests;

public class ProblemsTests
{
    [Theory]
    [InlineData("name", "/name")]
    [InlineData("a/b", "/a~1b")]
    [InlineData("a~b", "/a~0b")]
    [InlineData("~1", "/~01")]
    [InlineData("", "/")]
    public void PointersEscapeTildeBeforeSlash(string token, string pointer) => Assert.Equal(pointer, Problems.Pointer(token));

    [Fact]
    public void FieldErrorsAreCapped()
    {
        var errors = Enumerable.Range(0, 50).Select(i => new FieldError($"/f{i}", "is not allowed"));
        var problem = Assert.IsType<ProblemHttpResult>(Problems.Of(422, errors)).ProblemDetails;
        Assert.Equal(422, problem.Status);
        Assert.Equal(20, Assert.IsType<List<FieldError>>(problem.Extensions["errors"]).Count);
        Assert.Null(problem.Detail);
    }

    [Fact]
    public void NoErrorsMeansNoErrorsMember()
    {
        var problem = Assert.IsType<ProblemHttpResult>(Problems.Of(404)).ProblemDetails;
        Assert.False(problem.Extensions.ContainsKey("errors"));
    }
}

public class StoreTests
{
    private static readonly Identity Alice = new("tenant-a", "alice");

    [Fact]
    public void ProjectsAreFoundOnlyByTheirTenant()
    {
        using var store = new ProjectStore();
        var project = store.Create(Alice, "Roof", 5);
        Assert.True(ProjectStore.IsValidId(project.Id), project.Id);
        Assert.Equal(project, store.Find("tenant-a", project.Id));
        Assert.Null(store.Find("tenant-b", project.Id));
        Assert.Null(store.Find("tenant-a", project.Id.ToUpperInvariant()));
        Assert.Null(store.Find("tenant-a", Guid.NewGuid().ToString()));
    }

    [Fact]
    public void IdsAreDistinctVersion7Guids()
    {
        using var store = new ProjectStore();
        var ids = Enumerable.Range(0, 200).Select(_ => store.Create(Alice, "p", 1).Id).ToList();
        Assert.Equal(ids.Count, ids.Distinct().Count());
        Assert.All(ids, id => Assert.True(ProjectStore.IsValidId(id), id));
        Assert.False(ProjectStore.IsValidId(Guid.NewGuid().ToString()));
        Assert.False(ProjectStore.IsValidId(ids[0] + " "));
    }

    [Fact]
    public void TheViewHoldsOnlyPublicFields()
    {
        using var store = new ProjectStore();
        var project = store.Create(Alice, "Roof", 5);
        var json = System.Text.Json.JsonSerializer.Serialize(project.View());
        Assert.Equal($$"""{"id":"{{project.Id}}","name":"Roof","budgetCents":5}""", json);
    }

    [Fact]
    public void CapacityIsEnforced()
    {
        using var store = new ProjectStore(capacity: 2);
        store.Create(Alice, "a", 1);
        store.Create(Alice, "b", 1);
        Assert.Throws<StoreFullException>(() => store.Create(Alice, "c", 1));
    }

    [Fact]
    public void AClosedStoreRefusesEveryCall()
    {
        var store = new ProjectStore();
        var project = store.Create(Alice, "a", 1);
        Assert.False(store.IsClosed);
        store.Dispose();
        Assert.True(store.IsClosed);
        Assert.Throws<StoreClosedException>(() => store.Create(Alice, "b", 1));
        Assert.Throws<StoreClosedException>(() => store.Find("tenant-a", project.Id));
    }
}

public class TokenTests
{
    [Fact]
    public void DigestIsLowercaseSha256Hex() =>
        Assert.Equal("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad", TokenTable.Digest("abc"));

    [Fact]
    public void TokensAreFoundByDigestOnly()
    {
        var table = new TokenTable(Options.Create(new ServiceOptions { ApiTokens = Tokens.Entries() }));
        Assert.Equal(new Identity("tenant-a", "alice"), table.Find(Tokens.A));
        Assert.Equal(new Identity("tenant-b", "bob"), table.Find(Tokens.B));
        Assert.Null(table.Find(TokenTable.Digest(Tokens.A)));
        Assert.Null(table.Find(Tokens.A.ToUpperInvariant()));
        Assert.Null(table.Find(Tokens.A + " "));
    }
}

public class ServiceOptionsValidatorTests
{
    private const string Secret = "SECRET-value-123";

    private static ServiceOptions Valid(Action<ServiceOptions>? change = null)
    {
        var options = new ServiceOptions { RatesUrl = new Uri("https://rates.example/"), ApiTokens = Tokens.Entries() };
        change?.Invoke(options);
        return options;
    }

    private static ValidateOptionsResult Check(ServiceOptions options) => new ServiceOptionsValidator().Validate(null, options);

    [Fact]
    public void AValidConfigurationPasses()
    {
        Assert.True(Check(Valid()).Succeeded);
    }

    public static TheoryData<string, string> Urls => new()
    {
        { "https://rates.example/v1/", "ok" },
        { "http://127.0.0.1:8080/", "ok" },
        { "http://[::1]:8080/", "ok" },
        { "http://localhost:8080/", "ok" },
        { "http://rates.example/", "bad" },
        { $"https://user:{Secret}@rates.example/", "bad" },
        { $"https://rates.example/?key={Secret}", "bad" },
        { $"https://rates.example/#{Secret}", "bad" },
        { $"ftp://rates.example/{Secret}", "bad" },
        { $"file:///{Secret}", "bad" },
    };

    [Theory]
    [MemberData(nameof(Urls))]
    public void RatesUrlMustBeHttpsOrLoopbackWithoutCredentials(string url, string expected)
    {
        var result = Check(Valid(o => o.RatesUrl = new Uri(url)));
        Assert.Equal(expected == "ok", result.Succeeded);
        if (!result.Succeeded)
        {
            var message = Assert.Single(result.Failures!);
            Assert.StartsWith("Service:RatesUrl ", message);
            Assert.DoesNotContain(Secret, message);
            Assert.DoesNotContain("rates.example", message);
        }
    }

    [Fact]
    public void AMissingRatesUrlFails() => Assert.False(Check(Valid(o => o.RatesUrl = null)).Succeeded);

    public static TheoryData<string[]> BadTokens => new()
    {
        Array.Empty<string>(),
        new[] { Secret },
        new[] { $"tenant-a:alice:{Secret}" },
        new[] { "tenant-a:alice:" + TokenTable.Digest("x").ToUpperInvariant() },
        new[] { "Tenant-A:alice:" + TokenTable.Digest("x") },
        new[] { "tenant-a:alice:" + TokenTable.Digest("x") + ":extra" },
        new[] { "tenant-a:alice:" + TokenTable.Digest("x")[..63] },
        new[] { "tenant-a:alice:" + TokenTable.Digest("x"), Secret },
        Enumerable.Range(0, 1001).Select(i => $"t:u{i}:{TokenTable.Digest(i.ToString())}").ToArray(),
    };

    [Theory]
    [MemberData(nameof(BadTokens))]
    public void TokenEntriesMustBeDigestsAndTheMessageNeverQuotesThem(string[] tokens)
    {
        var result = Check(Valid(o => o.ApiTokens = tokens));
        var message = Assert.Single(result.Failures!);
        Assert.Equal("Service:ApiTokens must hold 1 to 1000 entries of the form tenant:user:sha256-hex.", message);
    }

    [Fact]
    public void AThousandTokensAreAllowed() =>
        Assert.True(Check(Valid(o => o.ApiTokens = Enumerable.Range(0, 1000).Select(i => $"t:u{i}:{TokenTable.Digest(i.ToString())}").ToArray())).Succeeded);

    [Theory]
    [InlineData(50, true)]
    [InlineData(49, false)]
    [InlineData(30_000, true)]
    [InlineData(30_001, false)]
    [InlineData(0, false)]
    public void UpstreamTimeoutIsBounded(int milliseconds, bool ok)
    {
        var result = Check(Valid(o => o.UpstreamTimeout = TimeSpan.FromMilliseconds(milliseconds)));
        Assert.Equal(ok, result.Succeeded);
        if (!ok) Assert.Equal("Service:UpstreamTimeout must be between 50 ms and 30 s.", Assert.Single(result.Failures!));
    }

    [Theory]
    [InlineData(1, true)]
    [InlineData(0, false)]
    [InlineData(-1, false)]
    [InlineData(1_048_576, true)]
    [InlineData(1_048_577, false)]
    public void BodyLimitIsBounded(int bytes, bool ok)
    {
        var result = Check(Valid(o => o.BodyLimitBytes = bytes));
        Assert.Equal(ok, result.Succeeded);
        if (!ok) Assert.Equal("Service:BodyLimitBytes must be between 1 and 1048576.", Assert.Single(result.Failures!));
    }

    [Fact]
    public void EveryProblemIsReportedAtOnce()
    {
        var result = Check(new ServiceOptions { UpstreamTimeout = TimeSpan.Zero, BodyLimitBytes = 0 });
        Assert.Equal(4, result.Failures!.Count());
    }
}

public class CreateProjectParsingTests
{
    private static (CreateProjectRequest? Value, int Status, List<FieldError>? Errors) Parse(string body) =>
        CreateProject.Parse(Encoding.UTF8.GetBytes(body));

    private static void Rejects(string body, int status, params string[] expected)
    {
        var (value, actualStatus, errors) = Parse(body);
        Assert.Null(value);
        Assert.Equal(status, actualStatus);
        Assert.Equal(expected, (errors ?? []).Select(e => $"{e.Pointer} {e.Detail}"));
    }

    [Fact]
    public void AValidBodyIsTrimmed()
    {
        var (value, _, errors) = Parse("""{"name":"  Roof  ","budgetCents":0}""");
        Assert.Null(errors);
        Assert.Equal(new CreateProjectRequest { Name = "Roof", BudgetCents = 0 }, value);
    }

    [Fact]
    public void BoundariesAreInclusive()
    {
        Assert.NotNull(Parse($$"""{"name":"{{new string('x', 100)}}","budgetCents":1000000000}""").Value);
        Assert.NotNull(Parse("""{"name":"x","budgetCents":0}""").Value);
        Rejects($$"""{"name":"{{new string('x', 101)}}","budgetCents":1}""", 422, "/name must be 1 to 100 characters");
        Rejects("""{"name":"x","budgetCents":1000000001}""", 422, "/budgetCents must be between 0 and 1000000000");
        Rejects("""{"name":"x","budgetCents":-1}""", 422, "/budgetCents must be between 0 and 1000000000");
    }

    [Fact]
    public void MissingAndBlankFieldsAreRequired()
    {
        Rejects("{}", 422, "/budgetCents is required", "/name is required");
        Rejects("""{"name":"   ","budgetCents":1}""", 422, "/name is required");
        Rejects("""{"name":null,"budgetCents":null}""", 422, "/budgetCents is required", "/name is required");
    }

    [Theory]
    [InlineData("""{"name":"x","budgetCents":"5"}""", "/budgetCents has the wrong type")]
    [InlineData("""{"name":"x","budgetCents":1.5}""", "/budgetCents has the wrong type")]
    [InlineData("""{"name":"x","budgetCents":1e3}""", "/budgetCents has the wrong type")]
    [InlineData("""{"name":"x","budgetCents":true}""", "/budgetCents has the wrong type")]
    [InlineData("""{"name":5,"budgetCents":1}""", "/name has the wrong type")]
    [InlineData("""{"name":["x"],"budgetCents":1}""", "/name has the wrong type")]
    [InlineData("""{"Name":"x","budgetCents":1}""", "/Name is not allowed")]
    [InlineData("""{"name":"x","budgetCents":1,"id":"y","a/b":1}""", "/a~1b is not allowed", "/id is not allowed")]
    [InlineData("[]", " must be a JSON object")]
    [InlineData("\"x\"", " must be a JSON object")]
    public void SchemaViolationsPointAtTheField(string body, params string[] expected) => Rejects(body, 422, expected);

    [Theory]
    [InlineData("")]
    [InlineData("{")]
    [InlineData("""{"name":"x","budgetCents":1} {}""")]
    [InlineData("""{"name":"x","name":"y","budgetCents":1}""")]
    [InlineData("""{"name":"x","budgetCents":1,}""")]
    [InlineData("""{"name":"x",/*c*/"budgetCents":1}""")]
    [InlineData("""{'name':"x","budgetCents":1}""")]
    public void MalformedJsonIsABadRequest(string body) => Rejects(body, 400);

    [Fact]
    public void NestingIsBounded()
    {
        Rejects("""{"x":""" + new string('[', 40) + new string(']', 40) + "}", 400);
        Rejects("""{"x":""" + new string('[', 20) + new string(']', 20) + "}", 422, "/x is not allowed");
    }

    private static QueryCollection Query(params (string Key, string[] Values)[] pairs) =>
        new(pairs.ToDictionary(p => p.Key, p => new StringValues(p.Values)));

    [Fact]
    public void BudgetQueryTakesExactlyOneKnownCurrency()
    {
        Assert.Equal("EUR", CreateProject.ParseBudgetQuery(Query(("currency", ["EUR"]))).Currency);
        string Errors(QueryCollection q) => string.Join("; ", CreateProject.ParseBudgetQuery(q).Errors!.Select(e => $"{e.Pointer} {e.Detail}"));
        Assert.Equal("/currency must be given once", Errors(Query()));
        Assert.Equal("/currency must be given once", Errors(Query(("currency", ["EUR", "GBP"]))));
        Assert.Equal("/currency must be one of EUR, GBP, JPY", Errors(Query(("currency", ["eur"]))));
        Assert.Equal("/currency must be one of EUR, GBP, JPY", Errors(Query(("currency", ["USD"]))));
        Assert.Equal("/a~1b is not allowed; /debug is not allowed", Errors(Query(("currency", ["EUR"]), ("debug", ["1"]), ("a/b", ["1"]))));
    }
}

public class AmountTests
{
    [Theory]
    [InlineData(101, 1.5, 152)]
    [InlineData(5, 0.5, 3)]
    [InlineData(7, 0.5, 4)]
    [InlineData(100, 1.005, 101)]
    [InlineData(0, 2.0, 0)]
    [InlineData(1_000_000_000, 1_000_000.0, 1_000_000_000_000_000)]
    public void ConversionRoundsHalfAwayFromZeroInDecimal(long cents, double rate, long expected) =>
        Assert.Equal(expected, ProjectsApp.AmountMinor(cents, rate));

    [Fact]
    public void BinaryRoundingWouldGetTheseWrong()
    {
        Assert.Equal(2, (long)Math.Round(5 * 0.5));
        Assert.Equal(100, (long)Math.Round(100 * 1.005, MidpointRounding.AwayFromZero));
    }
}
