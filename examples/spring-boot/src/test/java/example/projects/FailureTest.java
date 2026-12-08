package example.projects;

import static example.projects.support.Api.TOKEN_A;
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;

import example.projects.rates.RatesClient;
import example.projects.store.ProjectStore;
import example.projects.support.Api;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@TestPropertySource(properties = "service.rates-url=http://127.0.0.1:9/")
@ExtendWith(OutputCaptureExtension.class)
@DirtiesContext
class FailureTest {

    @org.springframework.test.context.DynamicPropertySource
    static void tokens(org.springframework.test.context.DynamicPropertyRegistry registry) {
        registry.add("service.api-tokens", Api::tokenEntries);
    }

    @LocalServerPort
    int port;

    @Autowired
    ProjectStore store;

    @MockitoBean
    RatesClient rates;

    @Test
    void unexpectedErrorsAreABare500WithTheDetailOnlyInTheLog(CapturedOutput output) {
        var api = new Api(port);
        when(rates.rate(anyString())).thenThrow(new IllegalStateException("SECRET failure detail"));
        String id = api.create(TOKEN_A, "Apollo", 100);

        var response = api.get("/projects/" + id + "/budget?currency=EUR", "token", TOKEN_A, "X-Request-Id", "trace-500");
        var problem = response.problem(500);
        assertThat(response.body()).doesNotContain("SECRET").doesNotContain("IllegalState");
        assertThat(problem.has("detail")).isFalse();
        assertThat(problem.has("errors")).isFalse();
        String logLine = output.getOut().lines().filter(l -> l.contains("unhandled error")).findFirst().orElseThrow();
        assertThat(logLine).contains("\"level\":\"ERROR\"", "SECRET failure detail", "\"requestId\":\"trace-500\"",
                "ProjectsController.budget");

        store.close();
        var closed = api.get("/projects/" + id, "token", TOKEN_A);
        closed.problem(500);
        assertThat(closed.body()).doesNotContain("closed");
        assertThat(output.getOut()).contains("project store is closed");
    }
}
