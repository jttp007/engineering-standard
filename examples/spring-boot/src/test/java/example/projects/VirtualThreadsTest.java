package example.projects;

import static org.assertj.core.api.Assertions.assertThat;

import example.projects.support.Api;
import example.projects.support.Blocking;
import example.projects.support.TestUpstream;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.stream.IntStream;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.server.context.WebServerApplicationContext;

/**
 * Twenty requests that each wait 500 ms on the upstream, against a Tomcat pool
 * of four platform threads.
 */
class VirtualThreadsTest {

    private final TestUpstream upstream = TestUpstream.start();

    @AfterEach
    void stop() {
        upstream.stop();
    }

    /** virtualThreads null keeps the application's own setting. */
    private Duration twentySlowRequests(Boolean virtualThreads) throws Exception {
        upstream.respond(exchange -> {
            try {
                Thread.sleep(500);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
            TestUpstream.send(exchange, 200, "{\"rate\":2}");
        });
        var args = new java.util.ArrayList<>(List.of(
                "--server.port=0",
                "--service.rates-url=" + upstream.url(),
                "--service.api-tokens=" + Api.tokenEntries(),
                "--server.tomcat.threads.max=4",
                "--server.tomcat.threads.min-spare=4"));
        if (virtualThreads != null) {
            args.add("--spring.threads.virtual.enabled=" + virtualThreads);
        }
        try (var context = new SpringApplicationBuilder(ProjectsApplication.class).run(args.toArray(String[]::new))) {
            var api = new Api(((WebServerApplicationContext) context).getWebServer().getPort());
            String id = api.create(Api.TOKEN_A, "Apollo", 100);
            long started = System.nanoTime();
            List<CompletableFuture<Api.Response>> calls = IntStream.range(0, 20)
                    .mapToObj(i -> CompletableFuture.supplyAsync(() ->
                            api.get("/projects/" + id + "/budget?currency=EUR", "token", Api.TOKEN_A), Blocking.EXECUTOR))
                    .toList();
            for (var call : calls) {
                assertThat(call.get().status()).isEqualTo(200);
            }
            return Duration.ofNanos(System.nanoTime() - started);
        }
    }

    @Test
    void withTheApplicationsVirtualThreadsBlockedRequestsDoNotQueue() throws Exception {
        assertThat(twentySlowRequests(null)).isLessThan(Duration.ofMillis(1800));
    }

    /** Spring Boot's default: five rounds of four requests, so at least 2.5 seconds. */
    @Test
    void withPlatformThreadsTheyQueue() throws Exception {
        assertThat(twentySlowRequests(false)).isGreaterThanOrEqualTo(Duration.ofMillis(2400));
    }
}
