package example.projects.config;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import jakarta.servlet.FilterChain;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.jackson.autoconfigure.JacksonAutoConfiguration;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.core.MethodParameter;
import org.springframework.http.ProblemDetail;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.TestingAuthenticationToken;
import org.springframework.security.web.authentication.AuthenticationConverter;
import org.springframework.security.web.authentication.AuthenticationFilter;
import org.springframework.web.context.request.ServletWebRequest;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;
import tools.jackson.databind.json.JsonMapper;

/** Framework defaults that the example changes, shown doing the wrong thing. */
class DefaultsTest {

    record Input(String name, Long budgetCents) {}

    private final ApplicationContextRunner jackson = new ApplicationContextRunner()
            .withConfiguration(AutoConfigurations.of(JacksonAutoConfiguration.class));

    @Test
    void springBootsJsonMapperIgnoresUnknownPropertiesAndCoercesValues() {
        jackson.run(context -> {
            var mapper = context.getBean(JsonMapper.class);
            // A client sets a field the API never offered, and nothing fails.
            assertThat(mapper.readValue("{\"name\":\"x\",\"budgetCents\":1,\"tenantId\":\"b\"}", Input.class))
                    .isEqualTo(new Input("x", 1L));
            assertThat(mapper.readValue("{\"name\":\"x\",\"budgetCents\":\"100\"}", Input.class).budgetCents()).isEqualTo(100);
            // 1.5 is silently truncated to 1.
            assertThat(mapper.readValue("{\"name\":\"x\",\"budgetCents\":1.5}", Input.class).budgetCents()).isEqualTo(1);
            assertThat(mapper.readValue("{\"name\":7,\"budgetCents\":1}", Input.class).name()).isEqualTo("7");
            // With duplicate names the last one wins; another parser may take the first.
            assertThat(mapper.readValue("{\"name\":\"a\",\"name\":\"b\",\"budgetCents\":1}", Input.class).name()).isEqualTo("b");
        });
    }

    @Test
    void theExamplesPropertiesAndCustomizerMakeItStrict() {
        jackson.withUserConfiguration(StrictJson.class)
                .withPropertyValues(
                        "spring.jackson.deserialization.fail-on-unknown-properties=true",
                        "spring.jackson.deserialization.accept-float-as-int=false",
                        "spring.jackson.mapper.allow-coercion-of-scalars=false",
                        "spring.jackson.read.strict-duplicate-detection=true")
                .run(context -> {
                    var mapper = context.getBean(JsonMapper.class);
                    for (String body : new String[] {
                            "{\"name\":\"x\",\"budgetCents\":1,\"tenantId\":\"b\"}",
                            "{\"name\":\"x\",\"budgetCents\":\"100\"}",
                            "{\"name\":\"x\",\"budgetCents\":1.5}",
                            "{\"name\":7,\"budgetCents\":1}",
                            "{\"name\":true,\"budgetCents\":1}",
                            "{\"name\":\"a\",\"name\":\"b\",\"budgetCents\":1}"}) {
                        assertThatThrownBy(() -> mapper.readValue(body, Input.class)).as(body)
                                .isInstanceOf(tools.jackson.core.JacksonException.class);
                    }
                    assertThat(mapper.readValue("{\"name\":\"x\",\"budgetCents\":1}", Input.class)).isEqualTo(new Input("x", 1L));
                });
    }

    @SuppressWarnings("unused")
    private void handler(UUID id) {}

    @Test
    void springsDefaultProblemDetailQuotesTheRejectedValue() throws Exception {
        var parameter = new MethodParameter(getClass().getDeclaredMethod("handler", UUID.class), 0);
        var mismatch = new MethodArgumentTypeMismatchException("<script>SECRET</script>", UUID.class, "id", parameter,
                new IllegalArgumentException("Invalid UUID string"));
        var response = new ResponseEntityExceptionHandler() {}
                .handleException(mismatch, new ServletWebRequest(new MockHttpServletRequest()));
        assertThat(response).isNotNull();
        assertThat(((ProblemDetail) response.getBody()).getDetail()).contains("<script>SECRET</script>");
    }

    @Test
    void anAuthenticationFiltersDefaultSuccessHandlerRedirects() throws Exception {
        AuthenticationManager manager = authentication -> new TestingAuthenticationToken("user", null, "ROLE_USER");
        AuthenticationConverter converter = request -> new TestingAuthenticationToken("user", "token");
        var filter = new AuthenticationFilter(manager, converter);
        var response = new MockHttpServletResponse();
        var reachedTheApi = new boolean[1];
        FilterChain chain = (request, res) -> reachedTheApi[0] = true;
        filter.doFilter(new MockHttpServletRequest("GET", "/projects"), response, chain);
        // Meant for login forms: the response is already a committed redirect
        // to "/" when the API handler runs, so the client never sees its answer.
        assertThat(response.getStatus()).isEqualTo(302);
        assertThat(response.getRedirectedUrl()).isEqualTo("/");
        assertThat(response.isCommitted()).isTrue();
        assertThat(reachedTheApi[0]).isTrue();
    }
}
