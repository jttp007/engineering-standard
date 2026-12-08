package example.projects;

import static org.assertj.core.api.Assertions.assertThat;

import example.projects.support.Api;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.InetAddress;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import org.apache.catalina.connector.Connector;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.boot.tomcat.TomcatWebServer;
import org.springframework.boot.web.server.context.WebServerApplicationContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

/** Tomcat's limits on real sockets, with short timeouts so the tests are quick. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT, properties = {
        "service.rates-url=http://127.0.0.1:9/",
        "server.tomcat.connection-timeout=500ms",
        "server.tomcat.keep-alive-timeout=500ms"})
class ServerLimitsTest {

    @DynamicPropertySource
    static void tokens(DynamicPropertyRegistry registry) {
        registry.add("service.api-tokens", Api::tokenEntries);
    }

    @LocalServerPort
    int port;

    @Autowired
    WebServerApplicationContext context;

    private Socket connect() throws IOException {
        var socket = new Socket(InetAddress.getLoopbackAddress(), port);
        socket.setSoTimeout(3000);
        return socket;
    }

    private static void write(Socket socket, String text) throws IOException {
        socket.getOutputStream().write(text.getBytes(StandardCharsets.US_ASCII));
        socket.getOutputStream().flush();
    }

    /** Reads until the server closes the connection; returns what it sent and how long that took. */
    private static Result readUntilClosed(Socket socket) throws IOException {
        long started = System.nanoTime();
        var received = new ByteArrayOutputStream();
        InputStream in = socket.getInputStream();
        byte[] buffer = new byte[8192];
        for (int n; (n = in.read(buffer)) != -1; ) {
            received.write(buffer, 0, n);
        }
        return new Result(received.toString(StandardCharsets.US_ASCII), Duration.ofNanos(System.nanoTime() - started));
    }

    private record Result(String received, Duration took) {}

    @Test
    void theConfiguredLimitsReachTheConnector() {
        Connector connector = ((TomcatWebServer) context.getWebServer()).getTomcat().getConnector();
        assertThat(connector.getProperty("connectionTimeout")).isEqualTo(500);
        assertThat(connector.getProperty("keepAliveTimeout")).isEqualTo(500);
        assertThat(connector.getProperty("maxKeepAliveRequests")).isEqualTo(1000);
        assertThat(connector.getProperty("maxHttpRequestHeaderSize")).isEqualTo(16384);
    }

    @Test
    void aConnectionThatSendsNothingIsClosed() throws IOException {
        try (var socket = connect()) {
            var result = readUntilClosed(socket);
            assertThat(result.received()).isEmpty();
            assertThat(result.took()).isBetween(Duration.ofMillis(300), Duration.ofSeconds(2));
        }
    }

    /**
     * The limitation: connection-timeout bounds each read, not the whole
     * header. A client that sends a header line every 300 ms holds the
     * connection for as long as it likes; a proxy in front has to cut it off.
     */
    @Test
    void aSlowlorisClientThatKeepsSendingIsNotCutOff() throws IOException, InterruptedException {
        try (var socket = connect()) {
            write(socket, "GET /livez HTTP/1.1\r\nHost: test\r\n");
            socket.setSoTimeout(50);
            for (int i = 0; i < 8; i++) {
                Thread.sleep(300);
                write(socket, "X-Slow-" + i + ": 1\r\n");
                try {
                    assertThat(socket.getInputStream().read()).as("server closed or answered after %d lines", i).isEqualTo(-2);
                } catch (SocketTimeoutException stillOpen) {
                    // nothing from the server: the connection is still open
                }
            }
            socket.setSoTimeout(3000);
            write(socket, "Connection: close\r\n\r\n");
            assertThat(readUntilClosed(socket).received()).startsWith("HTTP/1.1 200");
        }
    }

    @Test
    void oversizedHeadersAreRefused() throws IOException {
        try (var socket = connect()) {
            write(socket, "GET /livez HTTP/1.1\r\nHost: test\r\nX-Big: " + "a".repeat(32 * 1024) + "\r\n\r\n");
            assertThat(readUntilClosed(socket).received()).startsWith("HTTP/1.1 400");
        }
    }

    @Test
    void anIdleKeepAliveConnectionIsClosed() throws IOException {
        try (var socket = connect()) {
            write(socket, "GET /livez HTTP/1.1\r\nHost: test\r\n\r\n");
            byte[] buffer = new byte[4096];
            int n = socket.getInputStream().read(buffer);
            assertThat(new String(buffer, 0, n, StandardCharsets.US_ASCII)).startsWith("HTTP/1.1 200");
            var result = readUntilClosed(socket);
            assertThat(result.took()).isBetween(Duration.ofMillis(300), Duration.ofSeconds(2));
        }
    }

    @Test
    void aBodyThatStopsArrivingEndsTheRequest() throws IOException {
        try (var socket = connect()) {
            write(socket, "POST /projects HTTP/1.1\r\nHost: test\r\nAuthorization: Bearer " + Api.TOKEN_A
                    + "\r\nContent-Type: application/json\r\nContent-Length: 100\r\n\r\n{\"name\":");
            var result = readUntilClosed(socket);
            // Tomcat ends the request with 408 and forwards it to /error.
            assertThat(result.received()).startsWith("HTTP/1.1 408")
                    .contains("Content-Type: application/problem+json", "X-Content-Type-Options: nosniff",
                            "\"title\":\"Request Timeout\"")
                    .doesNotContain("/projects");
            assertThat(result.took()).isBetween(Duration.ofMillis(300), Duration.ofSeconds(2));
        }
    }
}
