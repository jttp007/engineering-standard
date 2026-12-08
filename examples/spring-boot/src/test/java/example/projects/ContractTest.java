package example.projects;

import static example.projects.support.Api.TOKEN_A;
import static example.projects.support.Api.TOKEN_A2;
import static example.projects.support.Api.TOKEN_B;
import static org.assertj.core.api.Assertions.assertThat;

import example.projects.support.Api;
import example.projects.support.TestUpstream;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import java.util.zip.GZIPOutputStream;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.ApplicationContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.web.method.HandlerMethod;
import org.springframework.web.servlet.mvc.method.RequestMappingInfo;
import org.springframework.web.servlet.mvc.method.annotation.RequestMappingHandlerMapping;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ExtendWith(OutputCaptureExtension.class)
class ContractTest {

    static final TestUpstream upstream = TestUpstream.start();
    static final String WELL_FORMED_ID = "8f14e45f-ceea-467f-a0e6-5b3f3c1a2b4d";

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("service.rates-url", upstream::url);
        registry.add("service.api-tokens", Api::tokenEntries);
        registry.add("service.upstream-timeout", () -> "300ms");
        registry.add("service.body-limit-bytes", () -> "1024");
    }

    @LocalServerPort
    int port;

    @Autowired
    ApplicationContext context;

    @Autowired
    @Qualifier("requestMappingHandlerMapping")
    RequestMappingHandlerMapping mappings;

    Api api() {
        return new Api(port);
    }

    @AfterEach
    void resetUpstream() {
        upstream.reset();
    }

    @Test
    void theProductionLimitsFromApplicationPropertiesReachTomcat() {
        var connector = ((org.springframework.boot.tomcat.TomcatWebServer)
                ((org.springframework.boot.web.server.context.WebServerApplicationContext) context).getWebServer())
                .getTomcat().getConnector();
        assertThat(connector.getProperty("connectionTimeout")).isEqualTo(10_000);
        assertThat(connector.getProperty("keepAliveTimeout")).isEqualTo(65_000);
        assertThat(connector.getProperty("maxKeepAliveRequests")).isEqualTo(1000);
        assertThat(connector.getProperty("maxHttpRequestHeaderSize")).isEqualTo(16_384);
        assertThat(context.getEnvironment().getProperty("server.shutdown")).isEqualTo("graceful");
        assertThat(context.getEnvironment().getProperty("spring.lifecycle.timeout-per-shutdown-phase")).isEqualTo("10s");
    }

    @Test
    void probesArePublic() {
        assertThat(api().get("/livez").status()).isEqualTo(200);
        assertThat(api().get("/readyz").status()).isEqualTo(200);
    }

    @Test
    void everyRouteOutsideThePublicListRequiresAToken() {
        List<String> checked = new ArrayList<>();
        for (Map.Entry<RequestMappingInfo, HandlerMethod> entry : mappings.getHandlerMethods().entrySet()) {
            RequestMappingInfo info = entry.getKey();
            for (String pattern : info.getPatternValues()) {
                String path = pattern.replace("{id}", WELL_FORMED_ID);
                var methods = info.getMethodsCondition().getMethods();
                List<String> verbs = methods.isEmpty() ? List.of("GET", "POST", "DELETE")
                        : methods.stream().map(Enum::name).toList();
                for (String verb : verbs) {
                    var response = api().send(verb, path, verb.equals("GET") ? null : "{}");
                    response.problem(401);
                    assertThat(response.header("WWW-Authenticate")).isEqualTo("Bearer realm=\"api\"");
                    checked.add(verb + " " + path);
                }
            }
        }
        // Spring Boot's own routes: actuator, the error page, and unknown paths.
        for (String path : List.of("/actuator", "/actuator/health", "/actuator/env", "/error", "/no-such-route")) {
            api().get(path).problem(401);
            checked.add("GET " + path);
        }
        assertThat(checked).hasSizeGreaterThanOrEqualTo(8);
    }

    @Test
    void unauthorizedIsAProblemWithABearerChallenge() {
        for (String header : List.of("", "Bearer unknown-token-0123456789abcdef", "Basic dGVuYW50LWE6c2VjcmV0",
                "Bearer short", "bearer " + TOKEN_A, "Bearer " + TOKEN_A + " extra")) {
            var response = header.isEmpty()
                    ? api().get("/projects/" + WELL_FORMED_ID)
                    : api().get("/projects/" + WELL_FORMED_ID, "Authorization", header);
            response.problem(401);
            assertThat(response.header("WWW-Authenticate")).as(header).isEqualTo("Bearer realm=\"api\"");
        }
    }

    @Test
    void createReturnsLocationAndOnlyPublicFields() {
        var response = api().post("/projects", "{\"name\":\"  Apollo  \",\"budgetCents\":1200}", "token", TOKEN_A);
        assertThat(response.status()).isEqualTo(201);
        var body = response.json();
        assertThat(body.propertyNames()).containsExactlyInAnyOrder("id", "name", "budgetCents");
        assertThat(body.path("name").asString()).isEqualTo("Apollo");
        assertThat(body.path("budgetCents").asLong()).isEqualTo(1200);
        assertThat(response.header("Location")).isEqualTo("/projects/" + body.path("id").asString());
        // Another user in the same tenant reads the same view.
        var again = api().get(response.header("Location"), "token", TOKEN_A2);
        assertThat(again.status()).isEqualTo(200);
        assertThat(again.json()).isEqualTo(body);
    }

    @Test
    void createRejectsWhatTheSchemaDoesNotAllow() {
        Map<String, List<String>> cases = new LinkedHashMap<>();
        cases.put("{\"name\":\"x\",\"budgetCents\":1,\"tenantId\":\"tenant-b\"}", List.of("/tenantId"));
        cases.put("{\"name\":\"x\",\"budgetCents\":\"100\"}", List.of("/budgetCents"));
        cases.put("{\"name\":\"x\",\"budgetCents\":1.5}", List.of("/budgetCents"));
        cases.put("{\"name\":\"x\",\"budgetCents\":5.0}", List.of("/budgetCents"));
        cases.put("{\"name\":\"x\",\"budgetCents\":1e3}", List.of("/budgetCents"));
        cases.put("{\"name\":\"x\",\"budgetCents\":true}", List.of("/budgetCents"));
        cases.put("{\"name\":\"x\",\"budgetCents\":null}", List.of("/budgetCents"));
        cases.put("{\"name\":\"x\",\"budgetCents\":-1}", List.of("/budgetCents"));
        cases.put("{\"name\":\"x\",\"budgetCents\":1000000001}", List.of("/budgetCents"));
        cases.put("{\"name\":null,\"budgetCents\":1}", List.of("/name"));
        cases.put("{\"name\":7,\"budgetCents\":1}", List.of("/name"));
        cases.put("{\"name\":true,\"budgetCents\":1}", List.of("/name"));
        cases.put("{\"name\":[\"x\"],\"budgetCents\":1}", List.of("/name"));
        cases.put("{\"name\":\"   \",\"budgetCents\":1}", List.of("/name"));
        cases.put("{\"name\":\"" + "é".repeat(101) + "\",\"budgetCents\":1}", List.of("/name"));
        cases.put("{}", List.of("/budgetCents", "/name"));
        cases.put("{\"name\":\"x\",\"budgetCents\":1,\"a/b~c\":1}", List.of("/a~1b~0c"));
        cases.forEach((body, pointers) -> {
            var problem = api().post("/projects", body, "token", TOKEN_A);
            problem.problem(422);
            assertThat(problem.pointers()).as(body).isEqualTo(pointers);
            assertThat(problem.json().path("title").asString()).isEqualTo("Unprocessable Content");
        });
        assertThat(api().post("/projects", "{\"name\":\"" + "é".repeat(100) + "\",\"budgetCents\":0}", "token", TOKEN_A)
                .status()).isEqualTo(201);
        // The messages say what is wrong, not just where.
        Map<String, String> details = new LinkedHashMap<>();
        details.put("{\"name\":\"x\",\"budgetCents\":1,\"tenantId\":\"b\"}", "is not allowed");
        details.put("{\"name\":\"x\",\"budgetCents\":\"5\"}", "has the wrong type");
        details.put("{\"name\":\"x\",\"budgetCents\":-1}", "must be greater than or equal to 0");
        details.forEach((body, detail) -> assertThat(api().post("/projects", body, "token", TOKEN_A).problem(422)
                .path("errors").get(0).path("detail").asString()).as(body).isEqualTo(detail));
    }

    @Test
    void errorsNeverEchoTheSubmittedValue() {
        for (String body : List.of(
                "{\"name\":[\"SECRET-1\"],\"budgetCents\":1}",
                "{\"name\":\"x\",\"budgetCents\":\"SECRET-2\"}",
                "{\"name\":\"x\",\"budgetCents\":1,\"role\":\"SECRET-3\"}",
                "{\"name\":\"" + "SECRET-4".repeat(20) + "\",\"budgetCents\":1}",
                "{\"name\":\"SECRET-5\",\"budgetCents\":",
                "{\"name\":\"SECRET-6\",\"budgetCents\":1} {\"SECRET-7\":1}")) {
            var response = api().post("/projects", body, "token", TOKEN_A);
            assertThat(response.status()).isIn(400, 422);
            assertThat(response.body()).doesNotContain("SECRET");
        }
    }

    @Test
    void malformedJsonAndDuplicateNamesAreABadRequest() {
        for (String body : List.of(
                "{\"name\":\"x\",\"budgetCents\":1} {}",
                "{\"name\":\"x\",\"budgetCents\":1",
                "{'name':'x'}",
                "{\"name\":\"x\",\"name\":\"y\",\"budgetCents\":1}",
                "[]",
                "null")) {
            api().post("/projects", body, "token", TOKEN_A).problem(400);
        }
    }

    @Test
    void bodyOverTheLimitIs413() {
        String big = "{\"name\":\"" + "x".repeat(2000) + "\",\"budgetCents\":1}";
        var declared = api().post("/projects", big, "token", TOKEN_A).problem(413);
        assertThat(declared.path("title").asString()).isEqualTo("Content Too Large");
        // No Content-Length: the body is sent chunked and cut off while it is read.
        var chunked = HttpRequest.BodyPublishers.ofInputStream(
                () -> new ByteArrayInputStream(big.getBytes(StandardCharsets.UTF_8)));
        api().send("POST", "/projects", chunked, "token", TOKEN_A).problem(413);
        // Anonymous clients are refused before the body is read.
        api().post("/projects", big).problem(401);
    }

    @Test
    void aDeclaredLengthOverTheLimitIsRefusedBeforeTheBodyArrives() throws IOException {
        try (var socket = new Socket("127.0.0.1", port)) {
            socket.setSoTimeout(2000);
            socket.getOutputStream().write(("POST /projects HTTP/1.1\r\nHost: localhost\r\n"
                    + "Authorization: Bearer " + TOKEN_A + "\r\nContent-Type: application/json\r\n"
                    + "Content-Length: 2000\r\n\r\n").getBytes(StandardCharsets.US_ASCII));
            // No body is sent: the answer must not wait for it.
            byte[] head = new byte[12];
            int n = socket.getInputStream().readNBytes(head, 0, head.length);
            assertThat(new String(head, 0, n, StandardCharsets.US_ASCII)).isEqualTo("HTTP/1.1 413");
        }
    }

    @Test
    void requestsTheFirewallRejectsAreABadRequestWithoutAToken() {
        // Spring Security's firewall refuses these before authentication and
        // Tomcat forwards the error to /error, which must not ask for a token.
        for (String path : List.of("/livez;x=1", "/projects/%2e%2e/admin", "/projects//x")) {
            var response = api().get(path);
            assertThat(response.status()).as(path).isEqualTo(400);
            response.problem(400);
        }
    }

    @Test
    void onlyUncompressedJsonIsAccepted() throws IOException {
        String valid = "{\"name\":\"x\",\"budgetCents\":1}";
        // Spring's own detail for this error quotes the Content-Type header.
        assertThat(api().post("/projects", valid, "token", TOKEN_A, "Content-Type", "text/plain; SECRET=1").problem(415)
                .has("detail")).isFalse();
        api().post("/projects", valid, "token", TOKEN_A, "Content-Type", "application/json-seq").problem(415);
        // Jackson would read these (it accepts application/*+json); consumes
        // limits the endpoint to application/json.
        api().post("/projects", valid, "token", TOKEN_A, "Content-Type", "application/merge-patch+json").problem(415);
        api().post("/projects", valid, "token", TOKEN_A, "Content-Type", "application/vnd.example+json").problem(415);
        var gzipped = new ByteArrayOutputStream();
        try (var out = new GZIPOutputStream(gzipped)) {
            out.write(valid.getBytes(StandardCharsets.UTF_8));
        }
        api().send("POST", "/projects", HttpRequest.BodyPublishers.ofByteArray(gzipped.toByteArray()),
                "token", TOKEN_A, "Content-Encoding", "gzip").problem(415);
        assertThat(api().post("/projects", valid, "token", TOKEN_A, "Content-Type", "application/json; charset=utf-8")
                .status()).isEqualTo(201);
    }

    @Test
    void notFoundLooksTheSameForOtherTenantsMissingAndMalformedIds() {
        String id = api().create(TOKEN_A, "Apollo", 100);
        var expected = api().get("/projects/" + id, "token", TOKEN_B).problem(404);
        ((tools.jackson.databind.node.ObjectNode) expected).remove("requestId");
        for (String path : List.of("/projects/" + WELL_FORMED_ID, "/projects/not-an-id",
                "/projects/" + id.toUpperCase(), "/projects/" + id + "/budget?currency=EUR")) {
            var problem = api().get(path, "token", TOKEN_B).problem(404);
            ((tools.jackson.databind.node.ObjectNode) problem).remove("requestId");
            assertThat(problem).as(path).isEqualTo(expected);
        }
    }

    @Test
    void unknownRoutesAndMethodsAreProblems() {
        String id = api().create(TOKEN_A, "Apollo", 100);
        api().get("/admin", "token", TOKEN_A).problem(404);
        api().get("/actuator/env", "token", TOKEN_A).problem(404);
        var wrongMethod = api().send("DELETE", "/projects/" + id, (String) null, "token", TOKEN_A);
        wrongMethod.problem(405);
        assertThat(wrongMethod.header("Allow")).isEqualTo("GET");
    }

    @Test
    void securityHeadersOnSuccessAndErrors() {
        String id = api().create(TOKEN_A, "Apollo", 100);
        upstream.respond(TestUpstream.answer(500, "{}"));
        Map<String, Api.Response> responses = new LinkedHashMap<>();
        responses.put("200", api().get("/projects/" + id, "token", TOKEN_A));
        responses.put("401", api().get("/projects/" + id));
        responses.put("404", api().get("/nope", "token", TOKEN_A));
        responses.put("422", api().post("/projects", "{}", "token", TOKEN_A));
        responses.put("502", api().get("/projects/" + id + "/budget?currency=EUR", "token", TOKEN_A));
        responses.forEach((name, response) -> {
            assertThat(response.status()).as(name).isEqualTo(Integer.parseInt(name));
            assertThat(response.header("Content-Security-Policy")).as(name).isEqualTo("default-src 'none'; frame-ancestors 'none'");
            assertThat(response.header("X-Content-Type-Options")).as(name).isEqualTo("nosniff");
            assertThat(response.header("X-Frame-Options")).as(name).isEqualTo("DENY");
            assertThat(response.header("Referrer-Policy")).as(name).isEqualTo("no-referrer");
            assertThat(response.header("Cache-Control")).as(name).contains("no-store");
            // HSTS is only sent on HTTPS requests; a forged X-Forwarded-Proto
            // does not make a request secure without a configured proxy.
            assertThat(response.header("Strict-Transport-Security")).as(name).isNull();
            assertThat(response.header("Server")).as(name).isNull();
            assertThat(response.header("X-Powered-By")).as(name).isNull();
        });
        assertThat(api().get("/livez", "X-Forwarded-Proto", "https").header("Strict-Transport-Security")).isNull();
    }

    @Test
    void requestIdIsReusedOnlyWhenSafe() {
        var safe = api().get("/nope", "X-Request-Id", "edge-123.abc_D");
        assertThat(safe.header("X-Request-Id")).isEqualTo("edge-123.abc_D");
        assertThat(safe.json().path("requestId").asString()).isEqualTo("edge-123.abc_D");
        for (String unsafe : List.of("has space", "<script>", "a".repeat(65))) {
            var response = api().get("/nope", "X-Request-Id", unsafe);
            assertThat(response.header("X-Request-Id")).isNotEqualTo(unsafe).hasSize(36);
            assertThat(response.json().path("requestId").asString()).isEqualTo(response.header("X-Request-Id"));
        }
    }

    @Test
    void budgetQueryIsStrict() {
        String path = "/projects/" + api().create(TOKEN_A, "Apollo", 100) + "/budget";
        Map<String, List<String>> cases = new LinkedHashMap<>();
        cases.put("", List.of("/currency"));
        cases.put("?currency=USD", List.of("/currency"));
        cases.put("?currency=eur", List.of("/currency"));
        cases.put("?currency=EUR&currency=GBP", List.of("/currency"));
        cases.put("?currency=EUR&debug=1", List.of("/debug"));
        cases.forEach((query, pointers) ->
                assertThat(api().get(path + query, "token", TOKEN_A).problem(422).path("errors").valueStream()
                        .map(e -> e.path("pointer").asString()).toList()).as(query).isEqualTo(pointers));
    }

    @Test
    void budgetIsConverted() {
        var seen = new AtomicReference<String>();
        upstream.respond(exchange -> {
            seen.set(exchange.getRequestURI().getPath() + " " + exchange.getRequestHeaders().getFirst("Accept"));
            TestUpstream.send(exchange, 200, "{\"rate\":0.5,\"source\":\"ignored\"}");
        });
        String id = api().create(TOKEN_A, "Apollo", 1001);
        var response = api().get("/projects/" + id + "/budget?currency=EUR", "token", TOKEN_A);
        assertThat(response.status()).isEqualTo(200);
        assertThat(response.json().path("currency").asString()).isEqualTo("EUR");
        assertThat(response.json().path("amountMinor").asLong()).isEqualTo(501);
        assertThat(seen.get()).isEqualTo("/rates/EUR application/json");
    }

    @Test
    void anUpstreamThatNeverAnswersIs504AfterTheDeadline() {
        var release = new CountDownLatch(1);
        upstream.respond(exchange -> {
            try {
                release.await(5, TimeUnit.SECONDS);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });
        try {
            String id = api().create(TOKEN_A, "Apollo", 100);
            long started = System.nanoTime();
            api().get("/projects/" + id + "/budget?currency=EUR", "token", TOKEN_A).problem(504);
            assertThat(Duration.ofNanos(System.nanoTime() - started)).isBetween(Duration.ofMillis(250), Duration.ofSeconds(2));
        } finally {
            release.countDown();
        }
    }

    @Test
    void upstreamFailuresAre502AndLoggedButNotQuoted(CapturedOutput output) {
        var followed = new AtomicBoolean();
        Map<String, com.sun.net.httpserver.HttpHandler> cases = new LinkedHashMap<>();
        cases.put("500", TestUpstream.answer(500, "SECRET upstream stack trace"));
        cases.put("404 with a valid body", TestUpstream.answer(404, "{\"rate\":0.5}"));
        cases.put("wrong type", TestUpstream.answer(200, "{\"rate\":\"SECRET\"}"));
        cases.put("negative rate", TestUpstream.answer(200, "{\"rate\":-1}"));
        cases.put("missing rate", TestUpstream.answer(200, "{\"value\":0.5}"));
        cases.put("not JSON", TestUpstream.answer(200, "SECRET <html>"));
        cases.put("too large", TestUpstream.answer(200, "{\"rate\":0.5,\"pad\":\"" + "x".repeat(100_000) + "\"}"));
        // The target would have answered 200: following it would succeed.
        cases.put("redirect", exchange -> {
            if (exchange.getRequestURI().getPath().startsWith("/elsewhere")) {
                followed.set(true);
                TestUpstream.send(exchange, 200, "{\"rate\":0.5}");
                return;
            }
            exchange.getResponseHeaders().set("Location", "/elsewhere/rates/EUR");
            TestUpstream.send(exchange, 302, "{\"rate\":0.5}");
        });
        String id = api().create(TOKEN_A, "Apollo", 100);
        cases.forEach((name, handler) -> {
            upstream.respond(handler);
            int warningsBefore = output.getOut().split("upstream error", -1).length;
            var response = api().get("/projects/" + id + "/budget?currency=EUR", "token", TOKEN_A);
            response.problem(502);
            assertThat(response.body()).as(name).doesNotContain("SECRET").doesNotContainIgnoringCase("upstream");
            assertThat(output.getOut().split("upstream error", -1).length).as(name).isGreaterThan(warningsBefore);
        });
        assertThat(followed).isFalse();
        assertThat(output.getOut()).contains("{\"level\":\"WARN\",\"logger\":\"example.projects.web.ProblemHandler\"}");
    }

    @Test
    void aClientThatDisconnectsDoesNotCancelTheUpstreamCall(CapturedOutput output) throws Exception {
        var entered = new CountDownLatch(1);
        var finished = new CountDownLatch(1);
        upstream.respond(exchange -> {
            entered.countDown();
            try {
                Thread.sleep(200);
                TestUpstream.send(exchange, 200, "{\"rate\":2}");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            } finally {
                finished.countDown();
            }
        });
        String id = api().create(TOKEN_A, "Apollo", 100);
        try (var socket = new Socket(InetAddress.getLoopbackAddress(), port)) {
            socket.getOutputStream().write(("GET /projects/" + id + "/budget?currency=EUR HTTP/1.1\r\nHost: test\r\n"
                    + "Authorization: Bearer " + TOKEN_A + "\r\n\r\n").getBytes(StandardCharsets.US_ASCII));
            assertThat(entered.await(2, TimeUnit.SECONDS)).isTrue();
        }
        // A blocking servlet request is not told that its client went away: the
        // call runs to completion, bounded only by its deadline.
        assertThat(finished.await(2, TimeUnit.SECONDS)).isTrue();
        Thread.sleep(200);
        assertThat(output.getOut()).doesNotContain("\"level\":\"ERROR\"");
    }

    @Test
    void readinessFollowsTheApplicationButLivenessDoesNot() {
        AvailabilityChangeEvent.publish(context, ReadinessState.REFUSING_TRAFFIC);
        try {
            assertThat(api().get("/readyz").status()).isEqualTo(503);
            assertThat(api().get("/livez").status()).isEqualTo(200);
        } finally {
            AvailabilityChangeEvent.publish(context, ReadinessState.ACCEPTING_TRAFFIC);
        }
        assertThat(api().get("/readyz").status()).isEqualTo(200);
    }
}
