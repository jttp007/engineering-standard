package example.projects.support;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** A small HTTP client for the tests, built on java.net.http. */
public final class Api {

    public static final String TOKEN_A = "tenant-a-token-0123456789abcdef";
    public static final String TOKEN_A2 = "tenant-a-second-user-0123456789";
    public static final String TOKEN_B = "tenant-b-token-0123456789abcdef";

    private static final JsonMapper JSON = JsonMapper.builder().build();
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .proxy(HttpClient.Builder.NO_PROXY)
            .build();

    private final String base;

    public Api(int port) {
        this.base = "http://127.0.0.1:" + port;
    }

    public static String sha256(String token) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(token.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    /** The service.api-tokens value for the three test tokens. */
    public static String tokenEntries() {
        return "tenant-a:alice:" + sha256(TOKEN_A) + ",tenant-a:amir:" + sha256(TOKEN_A2)
                + ",tenant-b:bo:" + sha256(TOKEN_B);
    }

    public record Response(int status, Map<String, List<String>> headers, String body) {
        public String header(String name) {
            return headers.entrySet().stream()
                    .filter(e -> e.getKey().equalsIgnoreCase(name))
                    .map(e -> e.getValue().getFirst())
                    .findFirst().orElse(null);
        }

        public JsonNode json() {
            return JSON.readTree(body);
        }

        /** Checks the problem details content type, status, and title, and returns the body. */
        public JsonNode problem(int expected) {
            if (status != expected) {
                throw new AssertionError("status " + status + ", want " + expected + "; body " + body);
            }
            if (!"application/problem+json".equals(header("Content-Type"))) {
                throw new AssertionError("Content-Type " + header("Content-Type") + "; body " + body);
            }
            JsonNode problem = json();
            if (problem.path("status").asInt() != expected || problem.path("title").asString("").isEmpty()) {
                throw new AssertionError("problem body " + body);
            }
            return problem;
        }

        public List<String> pointers() {
            return json().path("errors").valueStream().map(e -> e.path("pointer").asString()).toList();
        }
    }

    /** headers are name/value pairs; "token" is shorthand for a bearer Authorization header. */
    public Response send(String method, String path, HttpRequest.BodyPublisher body, String... headers) {
        var builder = HttpRequest.newBuilder(URI.create(base + path)).timeout(Duration.ofSeconds(10))
                .method(method, body == null ? HttpRequest.BodyPublishers.noBody() : body);
        if (body != null) {
            builder.header("Content-Type", "application/json");
        }
        for (int i = 0; i + 1 < headers.length; i += 2) {
            if (headers[i].equals("token")) {
                builder.header("Authorization", "Bearer " + headers[i + 1]);
            } else {
                builder.setHeader(headers[i], headers[i + 1]);
            }
        }
        try {
            HttpResponse<String> response = CLIENT.send(builder.build(), HttpResponse.BodyHandlers.ofString());
            return new Response(response.statusCode(), response.headers().map(), response.body());
        } catch (IOException e) {
            throw new AssertionError(e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new AssertionError(e);
        }
    }

    public Response send(String method, String path, String body, String... headers) {
        return send(method, path, body == null ? null : HttpRequest.BodyPublishers.ofString(body), headers);
    }

    public Response get(String path, String... headers) {
        return send("GET", path, (HttpRequest.BodyPublisher) null, headers);
    }

    public Response post(String path, String body, String... headers) {
        return send("POST", path, body, headers);
    }

    /** Creates a project as the holder of token and returns its ID. */
    public String create(String token, String name, long budget) {
        var response = post("/projects", "{\"name\":\"" + name + "\",\"budgetCents\":" + budget + "}", "token", token);
        if (response.status() != 201) {
            throw new AssertionError("create: " + response.status() + " " + response.body());
        }
        return response.json().path("id").asString();
    }
}
