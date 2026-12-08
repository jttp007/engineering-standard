package example.projects.security;

import jakarta.servlet.http.HttpServletRequest;
import java.util.regex.Pattern;
import org.springframework.http.HttpHeaders;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.authentication.AuthenticationConverter;

/** Reads {@code Authorization: Bearer <token>} with RFC 6750 token68 syntax and a length bound. */
final class BearerTokenConverter implements AuthenticationConverter {

    private static final Pattern BEARER = Pattern.compile("Bearer ([A-Za-z0-9._~+/-]{20,512}=*)");

    @Override
    public Authentication convert(HttpServletRequest request) {
        String header = request.getHeader(HttpHeaders.AUTHORIZATION);
        if (header == null) {
            return null; // anonymous: the authorization rules decide
        }
        var match = BEARER.matcher(header);
        if (!match.matches()) {
            throw new BadCredentialsException("malformed bearer credentials");
        }
        return ApiTokenAuthentication.unauthenticated(match.group(1));
    }
}
