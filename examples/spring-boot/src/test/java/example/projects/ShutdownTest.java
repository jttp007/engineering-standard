package example.projects;

import static org.assertj.core.api.Assertions.assertThat;

import example.projects.store.ProjectStore;
import example.projects.support.Api;
import example.projects.support.Blocking;
import example.projects.support.TestUpstream;
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.server.context.WebServerApplicationContext;
import org.springframework.context.ConfigurableApplicationContext;

/** Closing the context is what the JVM shutdown hook does on SIGTERM. */
class ShutdownTest {

    private final TestUpstream upstream = TestUpstream.start();
    private final CountDownLatch entered = new CountDownLatch(1);
    private final CountDownLatch release = new CountDownLatch(1);

    @AfterEach
    void stop() {
        release.countDown();
        upstream.stop();
    }

    private ConfigurableApplicationContext start(String shutdownPhaseTimeout) {
        upstream.respond(exchange -> {
            entered.countDown();
            try {
                release.await(10, TimeUnit.SECONDS);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
            TestUpstream.send(exchange, 200, "{\"rate\":2}");
        });
        return new SpringApplicationBuilder(ProjectsApplication.class).run(
                "--server.port=0",
                "--service.rates-url=" + upstream.url(),
                "--service.api-tokens=" + Api.tokenEntries(),
                "--service.upstream-timeout=10s",
                "--spring.lifecycle.timeout-per-shutdown-phase=" + shutdownPhaseTimeout);
    }

    private static boolean accepts(int port) {
        try (var socket = new Socket()) {
            socket.connect(new InetSocketAddress(InetAddress.getLoopbackAddress(), port), 200);
            return true;
        } catch (IOException e) {
            return false;
        }
    }

    @Test
    void inFlightRequestsFinishAndTheStoreClosesAfterTheServer() throws Exception {
        var context = start("5s");
        int port = ((WebServerApplicationContext) context).getWebServer().getPort();
        var store = context.getBean(ProjectStore.class);
        String id = new Api(port).create(Api.TOKEN_A, "Apollo", 100);
        try (var socket = new Socket(InetAddress.getLoopbackAddress(), port)) {
            socket.setSoTimeout(5000);
            socket.getOutputStream().write(("GET /projects/" + id + "/budget?currency=EUR HTTP/1.1\r\nHost: test\r\n"
                    + "Authorization: Bearer " + Api.TOKEN_A + "\r\n\r\n").getBytes(StandardCharsets.US_ASCII));
            assertThat(entered.await(5, TimeUnit.SECONDS)).isTrue();

            var closing = CompletableFuture.runAsync(context::close, Blocking.EXECUTOR);
            Thread.sleep(300);
            assertThat(closing).isNotDone();
            assertThat(accepts(port)).as("new connections during the drain").isFalse();
            assertThat(store.isClosed()).as("store closed while a request was in flight").isFalse();

            release.countDown();
            // The response arrives in full, and then Tomcat closes the
            // keep-alive connection (it does not send Connection: close).
            String received = new String(socket.getInputStream().readAllBytes(), StandardCharsets.US_ASCII);
            assertThat(received).startsWith("HTTP/1.1 200").contains("\"amountMinor\":200");
            closing.get(5, TimeUnit.SECONDS);
            assertThat(store.isClosed()).isTrue();
        }
    }

    @Test
    void theServerStopsWaitingWhenTheShutdownPhaseTimesOut() throws Exception {
        var context = start("500ms");
        int port = ((WebServerApplicationContext) context).getWebServer().getPort();
        var api = new Api(port);
        String id = api.create(Api.TOKEN_A, "Apollo", 100);
        var stuck = CompletableFuture.supplyAsync(() ->
                api.get("/projects/" + id + "/budget?currency=EUR", "token", Api.TOKEN_A), Blocking.EXECUTOR);
        assertThat(entered.await(5, TimeUnit.SECONDS)).isTrue();
        long started = System.nanoTime();
        context.close();
        assertThat(Duration.ofNanos(System.nanoTime() - started)).isBetween(Duration.ofMillis(400), Duration.ofSeconds(3));
        // The request does not get its answer: the connection is cut, or the
        // interrupted call ends in an error response.
        var outcome = stuck.handle((response, error) -> error != null ? -1 : response.status()).get(5, TimeUnit.SECONDS);
        assertThat(outcome).isNotEqualTo(200);
    }
}
