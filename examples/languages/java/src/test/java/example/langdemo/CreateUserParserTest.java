package example.langdemo;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertTrue;

import example.langdemo.CreateUserParser.CreateUser;
import example.langdemo.CreateUserParser.FieldError;
import example.langdemo.CreateUserParser.Result;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import tools.jackson.databind.json.JsonMapper;

class CreateUserParserTest {
    @SuppressWarnings("unchecked")
    static Stream<Map<String, Object>> vectors() throws Exception {
        String text = Files.readString(Path.of("..", "vectors", "create-user.json"));
        List<Map<String, Object>> all = JsonMapper.builder().build().readValue(text, List.class);
        assertTrue(all.size() >= 26, "shared vectors missing");
        return all.stream();
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("vectors")
    @SuppressWarnings("unchecked")
    void sharedVector(Map<String, Object> vector) {
        Result result = CreateUserParser.parse(vector.get("input"));
        if (Boolean.TRUE.equals(vector.get("ok"))) {
            Map<String, Object> want = (Map<String, Object>) vector.get("value");
            Result.Ok ok = assertInstanceOf(Result.Ok.class, result, String.valueOf(vector.get("name")));
            assertEquals(
                    new CreateUser((String) want.get("email"), (String) want.get("role"), (String) want.get("displayName")),
                    ok.value());
        } else {
            Result.Failed failed = assertInstanceOf(Result.Failed.class, result, String.valueOf(vector.get("name")));
            List<Map<String, String>> want = (List<Map<String, String>>) vector.get("errors");
            assertEquals(
                    want.stream().map(e -> new FieldError(e.get("field"), e.get("code"))).toList(),
                    failed.errors());
        }
    }

    @Test
    void lengthIsCountedInCodePointsNotUtf16Units() {
        // U+1F600 is one code point but two UTF-16 units: 80 of them is length() == 160.
        String name = "😀".repeat(80);
        assertEquals(160, name.length());
        assertInstanceOf(Result.Ok.class, CreateUserParser.parse(Map.of("email", "a@b.co", "displayName", name)));
    }

    @Test
    void stripAloneMissesNoBreakSpace() {
        // Why the parser does not use String.strip(): it keeps U+00A0, which JavaScript, Python, Go, Rust, and .NET trim.
        assertEquals("\u00a0Ada\u00a0", "\u00a0Ada\u00a0".strip());
        Result.Ok ok = assertInstanceOf(Result.Ok.class,
                CreateUserParser.parse(Map.of("email", "a@b.co", "displayName", "\u00a0Ada\u00a0")));
        assertEquals("Ada", ok.value().displayName());
    }

    @Test
    void theResultListCannotBeModifiedByTheCaller() {
        Result.Failed failed = assertInstanceOf(Result.Failed.class, CreateUserParser.parse(null));
        org.junit.jupiter.api.Assertions.assertThrows(UnsupportedOperationException.class, () -> failed.errors().clear());
    }
}
