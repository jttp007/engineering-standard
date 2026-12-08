package example.projects.security;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import example.projects.config.ServiceProperties;
import example.projects.store.Identity;
import java.net.URI;
import java.time.Duration;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.authentication.BadCredentialsException;

class BearerTokenConverterTest {

    private final BearerTokenConverter converter = new BearerTokenConverter();

    private ApiTokenAuthentication convert(String header) {
        var request = new MockHttpServletRequest();
        if (header != null) {
            request.addHeader("Authorization", header);
        }
        return (ApiTokenAuthentication) converter.convert(request);
    }

    @Test
    void readsToken68WithLengthBounds() {
        assertThat(convert(null)).isNull();
        assertThat(convert("Bearer abcdefghij0123456789._~+/-==").token()).isEqualTo("abcdefghij0123456789._~+/-==");
        assertThat(convert("Bearer " + "c".repeat(20)).token()).hasSize(20);
        assertThat(convert("Bearer " + "d".repeat(512)).token()).hasSize(512);
        for (String header : List.of("", "Bearer", "Bearer ", "bearer " + "a".repeat(20), "Basic " + "a".repeat(20),
                "Bearer " + "a".repeat(19), "Bearer " + "a".repeat(513), "Bearer " + "a".repeat(20) + " x",
                "Bearer  " + "a".repeat(20), "Bearer " + "a".repeat(20) + "\n", "Bearer abcdefghij0123456789=abc")) {
            assertThatThrownBy(() -> convert(header)).as(header).isInstanceOf(BadCredentialsException.class);
        }
    }

    @Test
    void theProviderLooksTokensUpByDigest() {
        String token = "tenant-a-token-0123456789abcdef";
        var properties = new ServiceProperties(URI.create("https://rates.example/"),
                List.of("tenant-a:alice:" + ApiTokenAuthenticationProvider.sha256Hex(token)), Duration.ofSeconds(2), 1024);
        var provider = new ApiTokenAuthenticationProvider(properties);
        var authenticated = provider.authenticate(ApiTokenAuthentication.unauthenticated(token));
        assertThat(authenticated.isAuthenticated()).isTrue();
        assertThat(authenticated.getPrincipal()).isEqualTo(new Identity("tenant-a", "alice"));
        assertThat(authenticated.getCredentials()).isNull();
        assertThatThrownBy(() -> provider.authenticate(ApiTokenAuthentication.unauthenticated(token + "x")))
                .isInstanceOf(BadCredentialsException.class);
        // SHA-256 of "abc" (FIPS 180-2 test vector).
        assertThat(ApiTokenAuthenticationProvider.sha256Hex("abc"))
                .isEqualTo("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    }
}
