package example.projects.rates;

import example.projects.config.ServiceProperties;
import java.io.IOException;
import java.io.InputStream;
import java.net.http.HttpClient;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.regex.Pattern;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/** Calls the exchange-rate service. */
@Component
public class RatesClient {

    static final int MAX_RESPONSE_BYTES = 16 * 1024;
    private static final Pattern CURRENCY_CODE = Pattern.compile("[A-Z]{3}");

    private final RestClient client;
    private final JsonMapper mapper;
    private final Duration timeout;

    public RatesClient(ServiceProperties properties, JsonMapper mapper) {
        var http = HttpClient.newBuilder()
                .connectTimeout(properties.upstreamTimeout())
                // A redirect is a contract violation: the 3xx itself is
                // returned and rejected, and its Location is never requested.
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
        var factory = new JdkClientHttpRequestFactory(http);
        // Spring applies this to the response headers and the body.
        factory.setReadTimeout(properties.upstreamTimeout());
        this.client = RestClient.builder()
                .baseUrl(properties.ratesUrl().toString())
                .requestFactory(factory)
                .build();
        this.mapper = mapper;
        this.timeout = properties.upstreamTimeout();
    }

    public double rate(String currency) {
        if (!CURRENCY_CODE.matcher(currency).matches()) {
            throw new IllegalArgumentException("invalid currency code");
        }
        long started = System.nanoTime();
        try {
            return client.get()
                    .uri("/rates/{currency}", currency)
                    .accept(MediaType.APPLICATION_JSON)
                    .exchange((request, response) -> {
                        if (response.getStatusCode().value() != 200) {
                            throw new UpstreamException("upstream answered " + response.getStatusCode().value());
                        }
                        return parse(response.getBody());
                    });
        } catch (ResourceAccessException e) {
            // Before the headers, a timeout is an HttpTimeoutException. While
            // the body is read, Spring closes the stream and the read fails
            // with a plain IOException, so the elapsed time decides.
            if (e.getCause() instanceof HttpTimeoutException
                    || Duration.ofNanos(System.nanoTime() - started).compareTo(timeout) >= 0) {
                throw new UpstreamTimeoutException(e);
            }
            throw new UpstreamException("upstream request failed", e);
        }
    }

    private double parse(InputStream body) throws IOException {
        byte[] bytes = body.readNBytes(MAX_RESPONSE_BYTES + 1);
        if (bytes.length > MAX_RESPONSE_BYTES) {
            throw new UpstreamException("upstream response too large");
        }
        JsonNode rate;
        try {
            rate = mapper.readTree(bytes).path("rate");
        } catch (JacksonException e) {
            throw new UpstreamException("upstream response is not JSON", e);
        }
        if (!rate.isNumber() || !(rate.doubleValue() > 0) || rate.doubleValue() > 1_000_000) {
            throw new UpstreamException("upstream response did not match the contract");
        }
        return rate.doubleValue();
    }
}
