package example.projects.security;

import example.projects.web.Problems;
import jakarta.servlet.DispatcherType;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.config.ObjectPostProcessor;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.intercept.AuthorizationFilter;
import org.springframework.security.web.authentication.AuthenticationFilter;
import org.springframework.security.web.header.HeaderWriterFilter;
import org.springframework.security.web.header.writers.ReferrerPolicyHeaderWriter.ReferrerPolicy;

@Configuration(proxyBeanMethods = false)
class SecurityConfig {

    @Bean
    AuthenticationEntryPoint problemEntryPoint(Problems problems) {
        return (request, response, exception) -> {
            response.setHeader(HttpHeaders.WWW_AUTHENTICATE, "Bearer realm=\"api\"");
            problems.write(request, response, HttpStatus.UNAUTHORIZED);
        };
    }

    @Bean
    SecurityFilterChain api(HttpSecurity http, ApiTokenAuthenticationProvider provider,
            AuthenticationEntryPoint entryPoint, Problems problems) {
        var bearer = new AuthenticationFilter(new ProviderManager(provider), new BearerTokenConverter());
        // The default success handler redirects (it is meant for login forms):
        // continue the request instead.
        bearer.setSuccessHandler((request, response, authentication) -> {});
        bearer.setFailureHandler(entryPoint::commence);

        return http
                .authorizeHttpRequests(requests -> requests
                        .requestMatchers(HttpMethod.GET, "/livez", "/readyz").permitAll()
                        // Tomcat's own error forwards; a client asking for /error
                        // directly still needs a token.
                        .dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()
                        // Everything else, unknown paths included, needs a token:
                        // anonymous clients learn nothing about the routes.
                        .anyRequest().authenticated())
                .addFilterBefore(bearer, AuthorizationFilter.class)
                .sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                // Bearer tokens only, never cookies: a browser cannot attach the
                // credential to a forged cross-site request.
                .csrf(AbstractHttpConfigurer::disable)
                .httpBasic(AbstractHttpConfigurer::disable)
                .formLogin(AbstractHttpConfigurer::disable)
                .logout(AbstractHttpConfigurer::disable)
                .requestCache(AbstractHttpConfigurer::disable)
                .exceptionHandling(errors -> errors
                        .authenticationEntryPoint(entryPoint)
                        .accessDeniedHandler((request, response, denied) ->
                                problems.write(request, response, HttpStatus.FORBIDDEN)))
                // Spring Security already sends nosniff, DENY framing, no-store
                // caching, and HSTS on HTTPS requests.
                .headers(headers -> {
                    headers.contentSecurityPolicy(csp -> csp.policyDirectives("default-src 'none'; frame-ancestors 'none'"))
                            .referrerPolicy(referrer -> referrer.policy(ReferrerPolicy.NO_REFERRER));
                    // Written before the handler runs rather than when the
                    // response is committed, so they survive Tomcat's forward
                    // to /error (where the header filter does not run again).
                    headers.addObjectPostProcessor(new ObjectPostProcessor<HeaderWriterFilter>() {
                        @Override
                        public <O extends HeaderWriterFilter> O postProcess(O filter) {
                            filter.setShouldWriteHeadersEagerly(true);
                            return filter;
                        }
                    });
                })
                .build();
    }
}
