package example.projects.web;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/** RFC 9457 problem details, with field errors that never carry the submitted value. */
@Component
public class Problems {

    /** One invalid field: an RFC 6901 JSON Pointer and a fixed message. */
    public record FieldError(String pointer, String detail) {}

    static final int MAX_FIELD_ERRORS = 20;

    private final JsonMapper mapper;

    public Problems(JsonMapper mapper) {
        this.mapper = mapper;
    }

    public static ProblemDetail of(HttpStatusCode status, HttpServletRequest request) {
        var problem = ProblemDetail.forStatus(status);
        String id = RequestIds.of(request);
        if (id != null) {
            problem.setProperty("requestId", id);
        }
        return problem;
    }

    public static ProblemDetail of(HttpStatusCode status, HttpServletRequest request, List<FieldError> errors) {
        var problem = of(status, request);
        problem.setProperty("errors", errors.stream().limit(MAX_FIELD_ERRORS).toList());
        return problem;
    }

    /** Escapes one reference token of a JSON Pointer. */
    public static String pointer(String token) {
        return "/" + token.replace("~", "~0").replace("/", "~1");
    }

    /** For filters and Spring Security handlers, which run outside Spring MVC. */
    public void write(HttpServletRequest request, HttpServletResponse response, HttpStatus status) throws IOException {
        response.setStatus(status.value());
        response.setContentType(MediaType.APPLICATION_PROBLEM_JSON_VALUE);
        mapper.writeValue(response.getOutputStream(), of(status, request));
    }
}
