package example.projects.web;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.UUID;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;
import org.springframework.core.MethodParameter;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.web.context.request.ServletWebRequest;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

class ProblemsTest {

    @Test
    void pointerEscaping() {
        assertThat(Problems.pointer("a")).isEqualTo("/a");
        assertThat(Problems.pointer("a/b")).isEqualTo("/a~1b");
        assertThat(Problems.pointer("m~n")).isEqualTo("/m~0n");
        assertThat(Problems.pointer("~1")).isEqualTo("/~01");
        assertThat(Problems.pointer("")).isEqualTo("/");
    }

    private void handler(UUID id) {}

    /** The counterpart of DefaultsTest's check of Spring's own handler. */
    @Test
    void theHandlerDropsSpringsDetailThatQuotesTheValue() throws Exception {
        var parameter = new MethodParameter(getClass().getDeclaredMethod("handler", UUID.class), 0);
        var mismatch = new MethodArgumentTypeMismatchException("<script>SECRET</script>", UUID.class, "id", parameter,
                new IllegalArgumentException("Invalid UUID string"));
        var response = new ProblemHandler().handleException(mismatch, new ServletWebRequest(new MockHttpServletRequest()));
        assertThat(response).isNotNull();
        assertThat(response.getStatusCode().value()).isEqualTo(400);
        var problem = (ProblemDetail) response.getBody();
        assertThat(problem).isNotNull();
        assertThat(problem.getDetail()).isNull();
        assertThat(problem.getTitle()).isEqualTo("Bad Request");
    }

    @Test
    void fieldErrorsAreCappedAtTwenty() {
        List<Problems.FieldError> many = IntStream.range(0, 30)
                .mapToObj(i -> new Problems.FieldError("/f" + i, "is not allowed")).toList();
        var problem = Problems.of(HttpStatus.UNPROCESSABLE_CONTENT, new MockHttpServletRequest(), many);
        assertThat((List<?>) problem.getProperties().get("errors")).hasSize(20);
        assertThat(problem.getTitle()).isEqualTo("Unprocessable Content");
    }
}
