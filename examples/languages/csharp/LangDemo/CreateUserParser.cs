using System.Globalization;
using System.Text;
using System.Text.Json;

namespace LangDemo;

public sealed record FieldError(string Field, string Code);

public sealed record CreateUser(string Email, string Role, string? DisplayName);

/// <summary>Either a value or a non-empty error list, never both.</summary>
public sealed record ParseResult(CreateUser? Value, IReadOnlyList<FieldError> Errors)
{
    public bool IsOk => Value is not null;
}

public static class CreateUserParser
{
    private static readonly HashSet<string> Known = new(["email", "role", "displayName"], StringComparer.Ordinal);

    private static bool HasControl(string s) =>
        s.EnumerateRunes().Any(r => Rune.GetUnicodeCategory(r) == UnicodeCategory.Control);

    private static bool HasSpace(string s) => s.EnumerateRunes().Any(Rune.IsWhiteSpace);

    // string.Length counts UTF-16 code units; count Unicode scalar values instead.
    private static int CodePoints(string s) => s.EnumerateRunes().Count();

    private static string? ParseEmail(JsonElement obj, List<FieldError> errors)
    {
        if (!obj.TryGetProperty("email", out JsonElement raw))
        {
            errors.Add(new FieldError("email", "required"));
            return null;
        }

        if (raw.ValueKind != JsonValueKind.String)
        {
            errors.Add(new FieldError("email", "invalid_email"));
            return null;
        }

        string email = raw.GetString()!.Trim();
        int length = CodePoints(email);
        int at = email.IndexOf('@', StringComparison.Ordinal);
        bool valid = length is >= 3 and <= 254
            && at > 0 && at == email.LastIndexOf('@') && at < email.Length - 1
            && !HasSpace(email) && !HasControl(email)
            && email[(at + 1)..].Contains('.', StringComparison.Ordinal) && !email.EndsWith('.');
        if (!valid)
        {
            errors.Add(new FieldError("email", "invalid_email"));
            return null;
        }

        return email;
    }

    private static string? ParseDisplayName(JsonElement obj, List<FieldError> errors)
    {
        if (!obj.TryGetProperty("displayName", out JsonElement raw))
        {
            return null;
        }

        if (raw.ValueKind != JsonValueKind.String)
        {
            errors.Add(new FieldError("displayName", "invalid_type"));
            return null;
        }

        string name = raw.GetString()!.Trim();
        if (name.Length == 0)
        {
            errors.Add(new FieldError("displayName", "required"));
        }
        else if (HasControl(name))
        {
            errors.Add(new FieldError("displayName", "invalid_characters"));
        }
        else if (CodePoints(name) > 80)
        {
            errors.Add(new FieldError("displayName", "too_long"));
        }
        else
        {
            return name;
        }

        return null;
    }

    /// <summary>Validate untrusted JSON. Returns the value, or all errors in a fixed order.</summary>
    public static ParseResult Parse(JsonElement input)
    {
        if (input.ValueKind != JsonValueKind.Object)
        {
            return new ParseResult(null, [new FieldError("$", "not_object")]);
        }

        var errors = new List<FieldError>();
        string? email = ParseEmail(input, errors);

        string role = "member";
        if (input.TryGetProperty("role", out JsonElement rawRole))
        {
            string? text = rawRole.ValueKind == JsonValueKind.String ? rawRole.GetString() : null;
            if (text is "member" or "viewer")
            {
                role = text;
            }
            else
            {
                errors.Add(new FieldError("role", "invalid_role"));
            }
        }

        string? displayName = ParseDisplayName(input, errors);

        List<string> unknown = input.EnumerateObject()
            .Select(p => p.Name)
            .Where(n => !Known.Contains(n))
            .Distinct(StringComparer.Ordinal)
            .ToList();
        unknown.Sort(StringComparer.Ordinal);
        errors.AddRange(unknown.Select(k => new FieldError(k, "unknown_field")));

        return errors.Count > 0 || email is null
            ? new ParseResult(null, errors.AsReadOnly())
            : new ParseResult(new CreateUser(email, role, displayName), []);
    }
}
