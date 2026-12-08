package example.projects.security;

import example.projects.store.Identity;
import java.util.List;
import org.springframework.security.authentication.AbstractAuthenticationToken;

/** A bearer API token before authentication, and the caller's identity after it. */
final class ApiTokenAuthentication extends AbstractAuthenticationToken {

    private final String token;
    private final Identity identity;

    private ApiTokenAuthentication(String token, Identity identity) {
        super(List.of());
        this.token = token;
        this.identity = identity;
        setAuthenticated(identity != null);
    }

    static ApiTokenAuthentication unauthenticated(String token) {
        return new ApiTokenAuthentication(token, null);
    }

    static ApiTokenAuthentication authenticated(Identity identity) {
        return new ApiTokenAuthentication(null, identity);
    }

    String token() {
        return token;
    }

    @Override
    public Object getCredentials() {
        return token;
    }

    @Override
    public Object getPrincipal() {
        return identity;
    }
}
