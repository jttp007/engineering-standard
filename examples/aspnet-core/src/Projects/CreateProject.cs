using System.ComponentModel.DataAnnotations;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace Projects;

public sealed record CreateProjectRequest
{
    [Required(ErrorMessage = "is required")]
    [StringLength(100, MinimumLength = 1, ErrorMessage = "must be 1 to 100 characters")]
    public string? Name { get; init; }

    [Required(ErrorMessage = "is required")]
    [Range(0, 1_000_000_000, ErrorMessage = "must be between 0 and 1000000000")]
    public long? BudgetCents { get; init; }
}

/// <summary>
/// Strict parsing of the create body. Malformed JSON, trailing data, and
/// duplicate names are a 400; a well-formed body that breaks the schema is a
/// 422 that points at the fields.
/// </summary>
public static class CreateProject
{
    private static readonly HashSet<string> Allowed = ["name", "budgetCents"];

    /// <summary>
    /// The opposite of the web defaults ASP.NET Core uses for request bodies,
    /// which match names without regard to case, read numbers from strings,
    /// ignore unknown members, and keep the last of duplicate names.
    /// </summary>
    public static readonly JsonSerializerOptions Strict = new(JsonSerializerOptions.Strict)
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        NumberHandling = JsonNumberHandling.Strict,
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
        MaxDepth = 32,
    };

    public static (CreateProjectRequest? Value, int Status, List<FieldError>? Errors) Parse(ReadOnlyMemory<byte> body)
    {
        JsonDocument document;
        try
        {
            document = JsonDocument.Parse(body, new JsonDocumentOptions { AllowDuplicateProperties = false, MaxDepth = 32 });
        }
        catch (JsonException)
        {
            return (null, StatusCodes.Status400BadRequest, null);
        }
        using (document)
        {
            if (document.RootElement.ValueKind != JsonValueKind.Object)
            {
                return (null, StatusCodes.Status422UnprocessableEntity, [new FieldError("", "must be a JSON object")]);
            }
            var unknown = document.RootElement.EnumerateObject()
                .Select(p => p.Name).Where(n => !Allowed.Contains(n)).Order(StringComparer.Ordinal)
                .Select(n => new FieldError(Problems.Pointer(n), "is not allowed")).ToList();
            if (unknown.Count > 0)
            {
                return (null, StatusCodes.Status422UnprocessableEntity, unknown);
            }
            CreateProjectRequest? request;
            try
            {
                request = document.RootElement.Deserialize<CreateProjectRequest>(Strict);
            }
            catch (JsonException e)
            {
                // e.Path is "$.name" or "$.budgetCents": the value had the wrong JSON type.
                var name = e.Path is { Length: > 2 } path ? path[2..] : "";
                return (null, StatusCodes.Status422UnprocessableEntity, [new FieldError(name.Length > 0 ? Problems.Pointer(name) : "", "has the wrong type")]);
            }
            request = request! with { Name = request.Name?.Trim() };
            var results = new List<ValidationResult>();
            if (!Validator.TryValidateObject(request, new ValidationContext(request), results, validateAllProperties: true))
            {
                var errors = results
                    .SelectMany(r => r.MemberNames.Select(m => new FieldError(Problems.Pointer(JsonNamingPolicy.CamelCase.ConvertName(m)), r.ErrorMessage ?? "is invalid")))
                    .OrderBy(e => e.Pointer, StringComparer.Ordinal).ToList();
                return (null, StatusCodes.Status422UnprocessableEntity, errors);
            }
            return (request, 0, null);
        }
    }

    public static readonly string[] Currencies = ["EUR", "GBP", "JPY"];

    /// <summary>Exactly one currency parameter from the list, and nothing else.</summary>
    public static (string? Currency, List<FieldError>? Errors) ParseBudgetQuery(IQueryCollection query)
    {
        var errors = new List<FieldError>();
        var currency = query["currency"];
        if (currency.Count != 1)
        {
            errors.Add(new FieldError("/currency", "must be given once"));
        }
        else if (!Currencies.Contains(currency[0], StringComparer.Ordinal))
        {
            errors.Add(new FieldError("/currency", "must be one of " + string.Join(", ", Currencies)));
        }
        errors.AddRange(query.Keys.Where(k => k != "currency").Order(StringComparer.Ordinal)
            .Select(k => new FieldError(Problems.Pointer(k), "is not allowed")));
        return errors.Count > 0 ? (null, errors) : (currency[0], null);
    }
}
