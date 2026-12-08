package example.projects.rates;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import example.projects.config.ServiceProperties;
import example.projects.support.Blocking;
import example.projects.support.TestUpstream;
import java.io.IOException;
import java.io.InputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import tools.jackson.databind.json.JsonMapper;

class RatesClientTest {

    private final TestUpstream upstream = TestUpstream.start();

    @AfterEach
    void stop() {
        upstream.stop();
    }

    private static RatesClient client(String url, Duration timeout) {
        var properties = new ServiceProperties(URI.create(url), List.of("t:u:" + "0".repeat(64)), timeout, 1024);
        return new RatesClient(properties, JsonMapper.builder().build());
    }

    private RatesClient client() {
        return client(upstream.url(), Duration.ofSeconds(1));
    }

    @Test
    void onlyCurrencyCodesReachTheUpstreamPath() {
        var paths = new AtomicReference<String>("");
        upstream.respond(exchange -> {
            paths.updateAndGet(p -> p + exchange.getRequestURI().getRawPath() + " ");
            TestUpstream.send(exchange, 200, "{\"rate\":2}");
        });
        assertThat(client().rate("EUR")).isEqualTo(2.0);
        for (String bad : List.of("../../admin", "EU/R", "eur", "EURO", "EU%", "")) {
            assertThatThrownBy(() -> client().rate(bad)).as(bad).isInstanceOf(IllegalArgumentException.class);
        }
        assertThat(paths.get()).isEqualTo("/rates/EUR ");
    }

    @Test
    void onlyA200WithAPositiveBoundedRateIsAnAnswer() {
        for (int status : List.of(201, 204, 302, 404, 429, 500)) {
            upstream.respond(TestUpstream.answer(status, "{\"rate\":2}"));
            assertThatThrownBy(() -> client().rate("EUR")).as("status %d", status).isInstanceOf(UpstreamException.class);
        }
        for (String body : List.of("{\"rate\":1000001}", "{\"rate\":0}", "{\"rate\":null}", "{\"rate\":\"2\"}", "[]", "{}")) {
            upstream.respond(TestUpstream.answer(200, body));
            assertThatThrownBy(() -> client().rate("EUR")).as(body).isInstanceOf(UpstreamException.class);
        }
        for (String body : List.of("{\"rate\":0.0001}", "{\"rate\":1000000}")) {
            upstream.respond(TestUpstream.answer(200, body));
            assertThat(client().rate("EUR")).as(body).isPositive();
        }
    }

    @Test
    void theResponseSizeLimitIsExact() {
        for (int size : List.of(RatesClient.MAX_RESPONSE_BYTES, RatesClient.MAX_RESPONSE_BYTES + 1)) {
            String body = "{\"rate\":1,\"p\":\"" + "x".repeat(size - 17) + "\"}";
            assertThat(body).hasSize(size);
            upstream.respond(TestUpstream.answer(200, body));
            if (size == RatesClient.MAX_RESPONSE_BYTES) {
                assertThat(client().rate("EUR")).isEqualTo(1.0);
            } else {
                assertThatThrownBy(() -> client().rate("EUR")).isInstanceOf(UpstreamException.class);
            }
        }
    }

    @Test
    void anUpstreamThatNeverAnswersTimesOutAndTheConnectionIsClosed() throws Exception {
        try (var silent = new ServerSocket(0, 1, InetAddress.getLoopbackAddress())) {
            var closedByClient = CompletableFuture.supplyAsync(() -> {
                try (Socket socket = silent.accept()) {
                    socket.setSoTimeout(5000);
                    InputStream in = socket.getInputStream();
                    while (in.read() != -1) {
                        // read the request, then wait for the client to give up
                    }
                    return true;
                } catch (IOException e) {
                    return false;
                }
            }, Blocking.EXECUTOR);
            long started = System.nanoTime();
            assertThatThrownBy(() -> client("http://127.0.0.1:" + silent.getLocalPort() + "/", Duration.ofMillis(300)).rate("EUR"))
                    .isInstanceOf(UpstreamTimeoutException.class);
            assertThat(Duration.ofNanos(System.nanoTime() - started)).isBetween(Duration.ofMillis(250), Duration.ofSeconds(2));
            assertThat(closedByClient.get(3, TimeUnit.SECONDS)).as("the client closed the connection").isTrue();
        }
    }

    @Test
    void theDeadlineCoversTheBodyToo() throws Exception {
        try (var slow = new ServerSocket(0, 1, InetAddress.getLoopbackAddress())) {
            CompletableFuture.runAsync(() -> {
                try (Socket socket = slow.accept()) {
                    socket.getInputStream().read(new byte[4096]);
                    var out = socket.getOutputStream();
                    out.write("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 100\r\n\r\n{\"rate\":"
                            .getBytes(StandardCharsets.US_ASCII));
                    out.flush();
                    Thread.sleep(3000);
                } catch (IOException | InterruptedException e) {
                    // the client gave up
                }
            }, Blocking.EXECUTOR);
            long started = System.nanoTime();
            assertThatThrownBy(() -> client("http://127.0.0.1:" + slow.getLocalPort() + "/", Duration.ofMillis(300)).rate("EUR"))
                    .isInstanceOf(UpstreamTimeoutException.class);
            assertThat(Duration.ofNanos(System.nanoTime() - started)).isLessThan(Duration.ofSeconds(2));
        }
    }

    @Test
    void anUnreachableUpstreamIsAnUpstreamError() throws IOException {
        int port;
        try (var closed = new ServerSocket(0, 1, InetAddress.getLoopbackAddress())) {
            port = closed.getLocalPort();
        }
        assertThatThrownBy(() -> client("http://127.0.0.1:" + port + "/", Duration.ofSeconds(1)).rate("EUR"))
                .isInstanceOf(UpstreamException.class);
    }

    @Test
    void redirectsAreNotFollowed() {
        var followed = new AtomicReference<Boolean>(false);
        upstream.respond(exchange -> {
            if (exchange.getRequestURI().getPath().equals("/elsewhere")) {
                followed.set(true);
                TestUpstream.send(exchange, 200, "{\"rate\":2}");
                return;
            }
            exchange.getResponseHeaders().set("Location", "/elsewhere");
            TestUpstream.send(exchange, 307, "{\"rate\":2}");
        });
        assertThatThrownBy(() -> client().rate("EUR")).isInstanceOf(UpstreamException.class);
        assertThat(followed.get()).isFalse();
    }
}
