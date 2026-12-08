package example.projects;

import static org.assertj.core.api.Assertions.assertThat;

import example.projects.support.Api;
import example.projects.support.Blocking;
import example.projects.support.TestUpstream;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

/** Starts the application in its own JVM and stops it the way Kubernetes does, with SIGTERM. */
class ProcessTest {

    private static final Pattern STARTED = Pattern.compile("Tomcat started on port (\\d+)");

    private final TestUpstream upstream = TestUpstream.start();
    private final List<String> lines = new CopyOnWriteArrayList<>();
    private final CompletableFuture<Void> outputClosed = new CompletableFuture<>();
    private Process process;

    @AfterEach
    void stop() {
        upstream.stop();
        if (process != null) {
            process.destroyForcibly();
        }
    }

    /** Everything the process wrote, once it has exited and its output is read. */
    private String output() throws Exception {
        outputClosed.get(10, TimeUnit.SECONDS);
        return String.join("\n", lines);
    }

    /** Starts the application and returns its port, or -1 if it exited first. */
    private int start(Map<String, String> env) throws Exception {
        String java = Path.of(System.getProperty("java.home"), "bin", "java").toString();
        var builder = new ProcessBuilder(java, "-cp", System.getProperty("java.class.path"),
                ProjectsApplication.class.getName());
        builder.environment().putAll(env);
        builder.redirectErrorStream(true);
        process = builder.start();
        var port = new CompletableFuture<Integer>();
        Thread.ofVirtual().start(() -> {
            try (var reader = new BufferedReader(new InputStreamReader(process.getInputStream(), StandardCharsets.UTF_8))) {
                for (String line; (line = reader.readLine()) != null; ) {
                    lines.add(line);
                    Matcher started = STARTED.matcher(line);
                    if (started.find()) {
                        port.complete(Integer.parseInt(started.group(1)));
                    }
                }
            } catch (IOException e) {
                // the process ended
            }
            port.complete(-1);
            outputClosed.complete(null);
        });
        return port.get(60, TimeUnit.SECONDS);
    }

    @Test
    void sigtermFinishesTheInFlightRequestAndExits() throws Exception {
        var entered = new CountDownLatch(1);
        upstream.respond(exchange -> {
            entered.countDown();
            try {
                Thread.sleep(500);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
            TestUpstream.send(exchange, 200, "{\"rate\":2}");
        });
        int port = start(Map.of("SERVER_PORT", "0", "SERVICE_RATES_URL", upstream.url(),
                "SERVICE_API_TOKENS", Api.tokenEntries()));
        assertThat(port).isPositive();
        var api = new Api(port);
        String id = api.create(Api.TOKEN_A, "Apollo", 100);
        var inFlight = CompletableFuture.supplyAsync(() ->
                api.get("/projects/" + id + "/budget?currency=EUR", "token", Api.TOKEN_A), Blocking.EXECUTOR);
        assertThat(entered.await(5, TimeUnit.SECONDS)).isTrue();

        // SIGTERM on Linux and macOS. Process.destroy() would also close the
        // pipes to the child, and its shutdown logs would be lost.
        process.toHandle().destroy();

        var response = inFlight.get(10, TimeUnit.SECONDS);
        assertThat(response.status()).isEqualTo(200);
        assertThat(response.json().path("amountMinor").asLong()).isEqualTo(200);
        assertThat(process.waitFor(15, TimeUnit.SECONDS)).isTrue();
        // The JVM exits with 128 + 15 after a SIGTERM, even when shutdown is clean.
        assertThat(process.exitValue()).isEqualTo(143);
        String output = output();
        assertThat(output).contains("Commencing graceful shutdown", "Graceful shutdown complete");
        assertThat(output.indexOf("Graceful shutdown complete")).isGreaterThan(output.indexOf("Commencing graceful shutdown"));
    }

    @Test
    void invalidConfigurationStopsStartupNamingThePropertiesButNotTheirValues() throws Exception {
        int port = start(Map.of("SERVER_PORT", "0",
                "SERVICE_RATES_URL", "https://admin:SECRET-PASSWORD@rates.example/",
                "SERVICE_API_TOKENS", "SECRET-TOKEN-VALUE"));
        assertThat(port).isEqualTo(-1);
        assertThat(process.waitFor(15, TimeUnit.SECONDS)).isTrue();
        assertThat(process.exitValue()).isEqualTo(1);
        String output = output();
        assertThat(output).contains("APPLICATION FAILED TO START", "service.apiTokensWellFormed", "service.ratesUrlAllowed");
        assertThat(output).doesNotContain("SECRET");
    }
}
