using Microsoft.AspNetCore.Mvc;

namespace Projects;

public sealed record FieldError(string Pointer, string Detail);

/// <summary>RFC 9457 problem details with fixed titles and no echoed input.</summary>
public static class Problems
{
    public const int MaxFieldErrors = 20;

    public static string Pointer(string token) => "/" + token.Replace("~", "~0", StringComparison.Ordinal).Replace("/", "~1", StringComparison.Ordinal);

    public static IResult Of(int status, IEnumerable<FieldError>? errors = null)
    {
        var problem = new ProblemDetails { Status = status };
        if (errors is not null)
        {
            problem.Extensions["errors"] = errors.Take(MaxFieldErrors).ToList();
        }
        return TypedResults.Problem(problem);
    }
}
