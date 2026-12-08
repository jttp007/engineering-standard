package example.projects.security;

import example.projects.config.ServiceProperties;
import example.projects.store.Identity;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.Map;
import org.springframework.security.authentication.AuthenticationProvider;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;

/**
 * Looks tokens up by their SHA-256 digest: the service never stores raw
 * tokens, and the lookup does not compare secret bytes.
 */
@Component
final class ApiTokenAuthenticationProvider implements AuthenticationProvider {

    private final Map<String, Identity> byDigest = new HashMap<>();

    ApiTokenAuthenticationProvider(ServiceProperties properties) {
        for (String entry : properties.apiTokens()) {
            String[] parts = entry.split(":", 3);
            byDigest.put(parts[2], new Identity(parts[0], parts[1]));
        }
    }

    static String sha256Hex(String token) {
        try {
            var digest = MessageDigest.getInstance("SHA-256").digest(token.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    @Override
    public Authentication authenticate(Authentication authentication) {
        String token = ((ApiTokenAuthentication) authentication).token();
        Identity identity = byDigest.get(sha256Hex(token));
        if (identity == null) {
            throw new BadCredentialsException("unknown token");
        }
        return ApiTokenAuthentication.authenticated(identity);
    }

    @Override
    public boolean supports(Class<?> authentication) {
        return ApiTokenAuthentication.class.isAssignableFrom(authentication);
    }
}
