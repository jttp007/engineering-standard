using System.Text;
using System.Text.Json;
using Microsoft.AspNetCore.Hosting.Server;
using Microsoft.AspNetCore.Hosting.Server.Features;
using Microsoft.AspNetCore.Server.Kestrel.Core;
using Microsoft.Extensions.Options;

namespace Projects.Tests;

/// <summary>
/// What the framework does when nobody chooses otherwise. Each test shows a
/// default the guide warns about, and that the example does not inherit it.
/// </summary>
public class DefaultsTests
{
    public sealed record Body(string? Name, long? BudgetCents);

    private static CancellationToken Ct => TestContext.Current.CancellationToken;

    private static async Task<(WebApplication App, Api Api)> StartBareAsync(Action<WebApplication> map, string environment = "Production", params string[] args)
    {
        var builder = WebApplication.CreateBuilder(new WebApplicationOptions
        {
            Args = ["--urls=http://127.0.0.1:0", .. args],
            EnvironmentName = environment,
            ContentRootPath = Path.GetTempPath(),
        });
        builder.Logging.ClearProviders();
        var app = builder.Build();
        map(app);
        await app.StartAsync(Ct);
        var url = app.Services.GetRequiredService<IServer>().Features.Get<IServerAddressesFeature>()!.Addresses.First();
        return (app, new Api(url));
    }

    [Fact]
    public void WebJsonDefaultsAcceptWhatTheStrictParserRefuses()
    {
        var web = JsonSerializerOptions.Web;
        Assert.Equal("x", JsonSerializer.Deserialize<Body>("""{"NAME":"x"}""", web)!.Name);
        Assert.Equal(5, JsonSerializer.Deserialize<Body>("""{"budgetCents":"5"}""", web)!.BudgetCents);
        Assert.Null(JsonSerializer.Deserialize<Body>("""{"name":null,"isAdmin":true}""", web)!.Name);
        Assert.Equal("y", JsonSerializer.Deserialize<Body>("""{"name":"x","name":"y"}""", web)!.Name);

        static int Status(string body) => CreateProject.Parse(Encoding.UTF8.GetBytes(body)).Status;
        Assert.Equal(422, Status("""{"NAME":"x","budgetCents":1}"""));
        Assert.Equal(422, Status("""{"name":"x","budgetCents":"5"}"""));
        Assert.Equal(422, Status("""{"name":"x","budgetCents":1,"isAdmin":true}"""));
        Assert.Equal(400, Status("""{"name":"x","name":"y","budgetCents":1}"""));
    }

    [Fact]
    public async Task MinimalApiBodyBindingUsesTheWebDefaults()
    {
        var (app, api) = await StartBareAsync(a => a.MapPost("/echo", (Body body) => body));
        await using (app)
        using (api)
        {
            var response = await api.PostAsync("/echo", """{"NAME":"x","budgetCents":"5","isAdmin":true,"name":"y"}""",
                "Content-Type", "application/merge-patch+json");
            Assert.Equal(200, response.Code);
            Assert.Equal("""{"name":"y","budgetCents":5}""", response.Body);
        }
    }

    [Fact]
    public async Task KestrelLimitsInConfigurationAreIgnoredWithoutBinding()
    {
        var (app, api) = await StartBareAsync(a => a.MapGet("/", () => "ok"), "Production",
            "--Kestrel:Limits:MaxRequestHeadersTotalSize=4096", "--Kestrel:AddServerHeader=false");
        await using (app)
        using (api)
        {
            var options = app.Services.GetRequiredService<IOptions<KestrelServerOptions>>().Value;
            Assert.Equal(32 * 1024, options.Limits.MaxRequestHeadersTotalSize);
            var response = await api.GetAsync("/", "X-Big", new string('a', 8000));
            Assert.Equal(200, response.Code);
            Assert.Equal("Kestrel", response.Header("Server"));
            Assert.Null(response.Header("Content-Security-Policy"));
        }
    }

    [Fact]
    public async Task TheDevelopmentEnvironmentShowsExceptionsButTheAppDoesNot()
    {
        var (bare, bareApi) = await StartBareAsync(a => a.MapGet("/boom", string () => throw new InvalidOperationException("connection string Password=hunter2")), "Development");
        await using (bare)
        using (bareApi)
        {
            var leaked = await bareApi.GetAsync("/boom", "Accept", "text/html");
            Assert.Equal(500, leaked.Code);
            Assert.Contains("hunter2", leaked.Body);
        }

        await using var upstream = await TestUpstream.StartAsync();
        await using var running = await RunningApp.StartAsync(upstream.Url, "--environment=Development");
        Assert.True(running.App.Environment.IsDevelopment());
        using var api = running.Api();
        var id = await api.CreateAsync(Tokens.A, "p", 1);
        running.Service<ProjectStore>().Dispose();
        var response = await api.GetAsync($"/projects/{id}", "token", Tokens.A, "Accept", "text/html");
        // No problem+json writer matches "Accept: text/html", so the body is
        // empty; what matters is that it is not the developer page.
        Assert.Equal(500, response.Code);
        Assert.Equal("", response.Body);
        Assert.Equal(response.Header("X-Request-Id"), Assert.Single(running.Logs.Entries, e => e.Level == LogLevel.Error).RequestId);
    }

    [Fact]
    public async Task ANewHttpClientWaits100SecondsAndFollowsRedirects()
    {
        using var plain = new HttpClient();
        Assert.Equal(TimeSpan.FromSeconds(100), plain.Timeout);

        await using var upstream = await TestUpstream.StartAsync();
        upstream.Respond(async context =>
        {
            if (context.Request.Path == "/start") { context.Response.Redirect("/target"); return; }
            await context.Response.WriteAsync("followed " + context.Request.Path, Ct);
        });
        Assert.Equal("followed /target", await plain.GetStringAsync(upstream.Url + "start", Ct));
        Assert.False(RatesClient.CreateHandler(TimeSpan.FromSeconds(1)).AllowAutoRedirect);
    }
}
