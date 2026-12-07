package example.langdemo;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.regex.Pattern;

/** Validates untrusted, already-decoded JSON (maps, lists, strings, numbers, booleans, null). */
public final class CreateUserParser {
    private CreateUserParser() {}

    public record FieldError(String field, String code) {}

    public record CreateUser(String email, String role, String displayName) {}

    public sealed interface Result {
        record Ok(CreateUser value) implements Result {}

        record Failed(List<FieldError> errors) implements Result {}
    }

    private static final Set<String> KNOWN = Set.of("email", "role", "displayName");

    private static boolean hasControl(String s) {
        return s.codePoints().anyMatch(cp -> Character.getType(cp) == Character.CONTROL);
    }

    // Unicode White_Space. String.strip() and Character.isWhitespace() exclude U+00A0 NO-BREAK SPACE.
    private static final Pattern EDGE_SPACE = Pattern.compile("^\\p{IsWhite_Space}+|\\p{IsWhite_Space}+$");
    private static final Pattern ANY_SPACE = Pattern.compile("\\p{IsWhite_Space}");

    private static String trim(String s) {
        return EDGE_SPACE.matcher(s).replaceAll("");
    }

    private static boolean hasSpace(String s) {
        return ANY_SPACE.matcher(s).find();
    }

    private static Object parseEmail(Map<?, ?> in, List<FieldError> errors) {
        if (!in.containsKey("email")) {
            errors.add(new FieldError("email", "required"));
            return null;
        }
        if (!(in.get("email") instanceof String raw)) {
            errors.add(new FieldError("email", "invalid_email"));
            return null;
        }
        String email = trim(raw);
        int length = email.codePointCount(0, email.length());
        int at = email.indexOf('@');
        boolean valid = length >= 3 && length <= 254
                && at > 0 && at == email.lastIndexOf('@') && at < email.length() - 1
                && !hasSpace(email) && !hasControl(email)
                && email.substring(at + 1).contains(".") && !email.endsWith(".");
        if (!valid) {
            errors.add(new FieldError("email", "invalid_email"));
            return null;
        }
        return email;
    }

    private static String parseDisplayName(Map<?, ?> in, List<FieldError> errors) {
        if (!in.containsKey("displayName")) {
            return null;
        }
        if (!(in.get("displayName") instanceof String raw)) {
            errors.add(new FieldError("displayName", "invalid_type"));
            return null;
        }
        String name = trim(raw);
        if (name.isEmpty()) {
            errors.add(new FieldError("displayName", "required"));
        } else if (hasControl(name)) {
            errors.add(new FieldError("displayName", "invalid_characters"));
        } else if (name.codePointCount(0, name.length()) > 80) { // String.length() counts UTF-16 units
            errors.add(new FieldError("displayName", "too_long"));
        } else {
            return name;
        }
        return null;
    }

    public static Result parse(Object input) {
        if (!(input instanceof Map<?, ?> in)) {
            return new Result.Failed(List.of(new FieldError("$", "not_object")));
        }
        List<FieldError> errors = new ArrayList<>();

        Object email = parseEmail(in, errors);

        String role = "member";
        if (in.containsKey("role")) {
            if (in.get("role") instanceof String s && (s.equals("member") || s.equals("viewer"))) {
                role = s;
            } else {
                errors.add(new FieldError("role", "invalid_role"));
            }
        }

        String displayName = parseDisplayName(in, errors);

        Set<String> unknown = new TreeSet<>(); // natural String order
        for (Object key : in.keySet()) {
            if (key instanceof String k && !KNOWN.contains(k)) {
                unknown.add(k);
            }
        }
        unknown.forEach(k -> errors.add(new FieldError(k, "unknown_field")));

        if (!errors.isEmpty() || !(email instanceof String e)) {
            return new Result.Failed(List.copyOf(errors));
        }
        return new Result.Ok(new CreateUser(e, role, displayName));
    }
}
