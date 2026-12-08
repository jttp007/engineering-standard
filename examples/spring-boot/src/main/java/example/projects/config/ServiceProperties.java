package example.projects.config;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import java.net.URI;
import java.time.Duration;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;
import org.hibernate.validator.constraints.time.DurationMax;
import org.hibernate.validator.constraints.time.DurationMin;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

/**
 * Validated at startup: the application does not start with a bad value.
 *
 * @param ratesUrl base URL of the exchange-rate service
 * @param apiTokens {@code tenant:user:sha256-hex} entries, one per API token
 * @param upstreamTimeout deadline for one call to the rate service, body included
 * @param bodyLimitBytes largest request body the API reads
 */
@Validated
@ConfigurationProperties("service")
public record ServiceProperties(
        @NotNull URI ratesUrl,
        @NotNull List<String> apiTokens,
        @NotNull @DurationMin(millis = 50) @DurationMax(seconds = 30) Duration upstreamTimeout,
        @Min(1) @Max(1_048_576) int bodyLimitBytes) {

    private static final Set<String> LOOPBACK = Set.of("localhost", "127.0.0.1", "[::1]");
    private static final Pattern TOKEN_ENTRY = Pattern.compile("[a-z0-9-]{1,40}:[a-z0-9-]{1,40}:[0-9a-f]{64}");

    /*
     * The two checks below are methods rather than constraints on the
     * properties themselves. When a constraint on a property fails, Spring
     * Boot's startup report prints the property's value; for these methods
     * it prints only "false". A raw token pasted where its digest belongs, or
     * a URL with a password, stays out of the logs.
     */

    /** One to 1000 {@code tenant:user:sha256-hex} entries. */
    @AssertTrue(message = "must hold 1 to 1000 entries of the form tenant:user:sha256-hex")
    public boolean isApiTokensWellFormed() {
        return apiTokens == null
                || (!apiTokens.isEmpty() && apiTokens.size() <= 1000
                        && apiTokens.stream().allMatch(entry -> entry != null && TOKEN_ENTRY.matcher(entry).matches()));
    }

    /** Plain HTTP only to loopback; never credentials, a query, or a fragment. */
    @AssertTrue(message = "must use https (http only for loopback) and carry no credentials, query, or fragment")
    public boolean isRatesUrlAllowed() {
        if (ratesUrl == null) {
            return true; // @NotNull reports it
        }
        if (!ratesUrl.isAbsolute() || ratesUrl.getHost() == null || ratesUrl.getRawUserInfo() != null
                || ratesUrl.getRawQuery() != null || ratesUrl.getRawFragment() != null) {
            return false;
        }
        return switch (ratesUrl.getScheme()) {
            case "https" -> true;
            case "http" -> LOOPBACK.contains(ratesUrl.getHost());
            default -> false;
        };
    }
}
