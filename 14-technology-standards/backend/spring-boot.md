---
id: technology.backend.spring-boot
status: draft
owner: Backend Standards Maintainer
last_reviewed: 2026-12-08
next_review: 2027-06-08
---
# Spring Boot

## Version context

Checked 2026-12-08:

- **Spring Boot 4.2.0** (19 November 2026) is current. It requires Java 17 or later (the documentation lists compatibility up to Java 27), Spring Framework 7.1, and Maven 3.6.3+ or Gradle 8.14+ or 9. Open-source support for a minor line lasts about a year; the endoflife.ai tracker lists December 2027 for 4.2. Plan one minor upgrade a year at least, and patch releases as they ship.
- **Versions resolved by Boot 4.2.0** in the example: Spring Framework 7.1.0, Spring Security 7.2.0, Tomcat 11.0.27, Jackson 3.1.8, Hibernate Validator 9.1.6.Final, and JUnit 6.1.3. Let the Boot parent or BOM choose them; override one only for a security fix, and remove the override at the next Boot release.
- **Changes since Boot 3 that affect code:**
  - Boot 4 is split into smaller modules with their own starters and packages. Web MVC applications use `spring-boot-starter-webmvc` and test with `spring-boot-starter-webmvc-test`; classes moved too (for example `org.springframework.boot.jackson.autoconfigure.JsonMapperBuilderCustomizer`).
  - Jackson 3 is the default JSON library (`tools.jackson` packages, `JsonMapper`). Some Jackson 2 habits fail: `JsonNode.asDouble()` throws on a non-numeric node.
  - Jakarta EE 11 (Servlet 6.1) and Tomcat 11.
- **Java.** Use a current LTS release: Java 25, or Java 21. Virtual threads need Java 21; on Java 21 a virtual thread that blocks inside `synchronized` pins its carrier thread, which Java 24 removed (JEP 491), so Java 25 is the better runtime for them.
- The tested example is [`examples/spring-boot`](../../examples/spring-boot/README.md): 59 tests on Java 21.0.13 and 25.0.5 here, also limited to two CPUs; CI runs Java 21 and 25.

## Recommended architecture and structure

- Package by capability (`projects`, `rates`, `security`, `config`), with controllers as thin transport adapters. Business rules do not depend on servlet or Spring MVC types.
- Use constructor injection and `@Configuration(proxyBeanMethods = false)` classes; no field injection.
- Bind configuration to `@ConfigurationProperties` records with `@Validated`, so the application refuses to start with bad settings instead of failing on the first request.
- Keep one `SecurityFilterChain` bean that lists the public routes explicitly and denies everything else.
- Choose Spring MVC with virtual threads for blocking I/O (JDBC, blocking HTTP clients). Choose WebFlux only when the whole call path is non-blocking; never block on the event loop.
- Put `@Transactional` on application operations, not on controllers or repositories, and keep persistence entities separate from request and response types.

## Conventions and dependencies

- Use the Boot parent or BOM, the Maven or Gradle wrapper, and a reproducible build (`project.build.outputTimestamp` in Maven). Compile with `-Xlint:all -Werror`.
- Put the settings that change behaviour in `application.properties` and test that they reach the running server, because Boot's defaults are not the values a production API wants (see the security section).
- `SpringApplicationBuilder.properties(...)` sets default properties, which `application.properties` overrides. In tests, pass overrides as command-line arguments (`run("--name=value")`) or with `@DynamicPropertySource`, or the test may silently run with the production value.
- Log with Boot's structured logging (`logging.structured.format.console=ecs` or `logstash`): one JSON object per line, with MDC values such as a request ID.
- Keep secrets in environment variables or a secret store, bound to properties; never commit them to `application.properties`.

## Security requirements

- **Strict JSON.** Boot's default `JsonMapper` ignores unknown properties, turns `"100"` into a `Long`, truncates `1.5` to `1`, turns `7` into the `String` `"7"`, and keeps the last of duplicate member names (all shown by the example's `DefaultsTest`). Set:

  ```properties
  spring.jackson.deserialization.fail-on-unknown-properties=true
  spring.jackson.deserialization.accept-float-as-int=false
  spring.jackson.mapper.allow-coercion-of-scalars=false
  spring.jackson.read.strict-duplicate-detection=true
  spring.jackson.factory.constraints.read.max-nesting-depth=32
  ```

  Numbers and booleans still become strings; refuse them with a `JsonMapperBuilderCustomizer` that sets the `Textual` coercion to `Fail` for integer, float, and boolean input. Use wrapper types (`Long`) with `@NotNull` for required numbers.
- **Error responses.** Enable problem details by extending `ResponseEntityExceptionHandler`, and replace Spring's `detail` texts: the default for a type mismatch quotes the rejected value, and the one for an unsupported media type quotes the `Content-Type` header. Map Jackson errors to 422 with JSON Pointers, malformed bodies to 400, and anything unexpected to a bare 500 with the detail only in the log. Render Tomcat's own errors (such as its 408) through an `ErrorController` in the same format.
- **Authentication.** For tokens, use Spring Security's OAuth 2.0 resource server where an identity provider issues them. For other bearer schemes, an `AuthenticationFilter` with an `AuthenticationConverter` and provider works, but replace its default success handler: it is meant for login forms, and in the example's test it commits a 302 to `/` and still runs the rest of the chain. Disable sessions, form login, HTTP Basic, logout, and the request cache for a token API.
- **Authorization.** List public routes (`/livez`, `/readyz`) and permit Tomcat's error dispatch, then `anyRequest().authenticated()`, so unknown paths need a token too. Test it with a walk over `RequestMappingHandlerMapping`, the Actuator endpoints, and `/error`. Scope lookups by tenant with identical 404s, and follow the [authorization standard](../../06-security/authorization.md).
- **CSRF.** Keep CSRF protection on for any cookie or session authentication. Disabling it is correct only when the credential is a header a browser will not attach on its own, as in the example.
- **Security headers.** Spring Security sends `nosniff`, `DENY` framing, and `no-store` caching, and HSTS only on secure requests. A forged `X-Forwarded-Proto` does not make a request secure unless `server.forward-headers-strategy` trusts a proxy; Boot sets that strategy to `native` by itself on Kubernetes, Cloud Foundry, and Heroku, where Tomcat then trusts `X-Forwarded-*` from private addresses, so make sure the proxy in front overwrites those headers. Add a Content Security Policy and a referrer policy. Its header filter does not run again when Tomcat forwards to `/error`, so write the headers eagerly (`HeaderWriterFilter.setShouldWriteHeadersEagerly(true)`), or Tomcat's error responses go out without them.
- **Request bodies.** Spring MVC has no request-size limit of its own for JSON (Tomcat's `max-swallow-size` and `max-http-form-post-size` do not cap it). Add a filter after authentication that answers 413 on a declared length over the limit and counts a chunked body as it is read, and refuses `Content-Encoding`. Declare `consumes = APPLICATION_JSON_VALUE` on endpoints that take JSON.
- **Configuration secrets.** When a Bean Validation constraint on a `@ConfigurationProperties` field fails, Boot's startup report prints the value. Validate secrets and URLs with `@AssertTrue` methods, which report only `false`; the example's child-process test checks that the secret never appears.
- **Actuator.** Expose only `health` (with `show-details=never`) on the main port, and anything else on a separate management port behind network controls. `/actuator/env`, `/heapdump`, and `/threaddump` leak secrets.
- **Outbound calls.** `RestClient` on the JDK `HttpClient` with `Redirect.NEVER`, a connect timeout, and a read timeout (`JdkClientHttpRequestFactory.setReadTimeout`, which also covers the body); a size cap on the body; a status and shape check; and validated path variables. See [API security](../../06-security/api-security.md).

## Testing strategy

- Use `@SpringBootTest(webEnvironment = RANDOM_PORT)` with a real HTTP client for contract tests, `@DynamicPropertySource` for per-test settings, and `@MockitoBean` to inject failures. Use raw sockets for Tomcat's timeouts and graceful shutdown.
- Test the defaults you change, not only your configuration: a test that shows the default coercing `"100"` keeps the reason for the property visible.
- Start the application in a child JVM to test `SIGTERM`, exit codes, and startup failure output.
- Test that the limits in `application.properties` reach Tomcat (read them from the connector), because a typo in a property name is silently ignored.

## Performance considerations

- With `spring.threads.virtual.enabled=true`, each request runs on a virtual thread. In the example's test, 20 requests blocked on a slow upstream with only 4 Tomcat threads finished in under 1.8 seconds; with platform threads they queued and took at least 2.4 seconds. Bound what the virtual threads call instead: connection pools, outbound concurrency, and rate limits.
- The JDK `HttpClient` completes responses on `CompletableFuture`'s default executor, the common `ForkJoinPool`. On Java 25 with two CPUs that pool has one worker: in the example's first CI run, a test task sleeping there stalled the next outbound call until its timeout (Java 21 runs such tasks on new threads when the pool would have one worker). Never run blocking work with `supplyAsync` or `runAsync` without an executor.
- A blocking servlet request is not told that its client disconnected: the example's test shows the upstream call running to its deadline after the client has gone. Keep outbound deadlines short.
- Tomcat's `connection-timeout` applies to each read, not to the whole header or body. A slowloris client that sends a header line every 300 ms was never cut off by a 500 ms timeout in the tests. Put a reverse proxy or load balancer with a total header timeout in front of Tomcat.
- Size the JVM heap from the container's memory limit (`-XX:MaxRAMPercentage`), measure startup, and consider class-data sharing (CDS) or AOT caches where start time matters.
- Keep `server.tomcat.keep-alive-timeout` above the load balancer's idle timeout.

## Deployment standards

- Package an executable JAR or a layered image built by the Boot plugin, run as a non-root user, with the JVM as PID 1 or under a minimal init so it receives `SIGTERM`.
- Set `server.shutdown=graceful` (the default since Boot 3.4) and `spring.lifecycle.timeout-per-shutdown-phase` below the platform's kill timeout. In the tests, Tomcat finished in-flight requests, refused new connections, closed keep-alive connections after the response (without `Connection: close`), and closed beans such as pools only after the drain. When the phase timed out, the remaining request did not get its answer.
- A JVM stopped by `SIGTERM` exits with code 143 (128 + 15) after the shutdown hooks run; treat it as a clean stop in the platform's restart policy.
- Enable the probe groups (`management.endpoint.health.probes.enabled=true`, `add-additional-paths=true`) and point liveness at `/livez` and readiness at `/readyz`. Readiness turns false when shutdown starts.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Keep the filter chain as the transport and security boundary (request ID first, then security, then the body limit), method authorization close to the operation, and `@Transactional` ownership at the application use case. Validate configuration properties before serving traffic. In WebFlux, keep blocking persistence and clients off the event loop or use an explicitly bounded bridge.

## Common anti-patterns

- Relying on Boot's default `JsonMapper` for input validation, or on primitive fields that turn a missing value into 0.
- Returning Spring's default `ProblemDetail` texts, or exception messages, to clients.
- `permitAll()` on broad patterns, or authorization rules that let unknown paths through.
- An `AuthenticationFilter` (or a hand-written filter) that keeps the redirecting default success handler.
- Field injection, giant service classes, and `@Transactional` on controllers.
- Exposing Actuator endpoints other than health on the public port.
- Assuming `server.tomcat.connection-timeout` protects against slow clients.
- Blocking calls inside WebFlux handlers.
- Test-only property overrides that `application.properties` silently overrides.

## Production readiness checklist

- [ ] Supported Boot minor and patch release; Java 25 or 21 LTS; versions from the Boot BOM.
- [ ] Strict JSON properties and the `Textual` coercion customizer; 422 and 400 problem details without echoed input or Spring's default details.
- [ ] One deny-by-default filter chain with a route-walk test; CSRF on wherever cookies authenticate.
- [ ] CSP and referrer policy added; headers written eagerly; HSTS behind a trusted proxy configuration.
- [ ] Body size and encoding filter after authentication; `consumes` on JSON endpoints.
- [ ] Validated configuration properties that never print secrets.
- [ ] Only `health` on the public port; probes on `/livez` and `/readyz`.
- [ ] Outbound clients with timeouts, no redirects, a size cap, and response checks.
- [ ] Graceful shutdown with a phase timeout, tested in a child process; a proxy with a total header timeout in front of Tomcat.
- [ ] Structured logs with request IDs; virtual threads with bounded downstream pools.

## Implementation examples

From [`examples/spring-boot`](../../examples/spring-boot/README.md). One stateless chain that denies by default and keeps the error forward's headers:

```java
var bearer = new AuthenticationFilter(new ProviderManager(provider), new BearerTokenConverter());
bearer.setSuccessHandler((request, response, authentication) -> {}); // the default redirects
bearer.setFailureHandler(entryPoint::commence);

return http
        .authorizeHttpRequests(requests -> requests
                .requestMatchers(HttpMethod.GET, "/livez", "/readyz").permitAll()
                .dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()
                .anyRequest().authenticated())
        .addFilterBefore(bearer, AuthorizationFilter.class)
        .sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .csrf(AbstractHttpConfigurer::disable) // bearer header only, never cookies
        .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives("default-src 'none'; frame-ancestors 'none'"))
                .referrerPolicy(referrer -> referrer.policy(ReferrerPolicy.NO_REFERRER)))
        .build();
```

Configuration that fails startup without printing the value:

```java
@Validated
@ConfigurationProperties("service")
public record ServiceProperties(@NotNull URI ratesUrl, @NotNull List<String> apiTokens, ...) {
    @AssertTrue(message = "must hold 1 to 1000 entries of the form tenant:user:sha256-hex")
    public boolean isApiTokensWellFormed() { ... }
}
```

The example's `ServerLimitsTest` records the Tomcat behaviour this guide relies on: a connection that sends nothing is closed after `connection-timeout`, oversized headers get a 400 (not 431), a stalled body gets a 408, and a slowloris client that keeps sending is not cut off.

## References

- [Spring Boot documentation](https://docs.spring.io/spring-boot/index.html) and [system requirements](https://docs.spring.io/spring-boot/system-requirements.html) (checked 2026-12-08)
- [Spring Boot 4.2 dependency versions](https://docs.spring.io/spring-boot/4.2/appendix/dependency-versions/) (checked 2026-12-08)
- [Spring Boot 4.2 support status](https://endoflife.ai/spring-boot/4.2) (third-party tracker; checked 2026-12-08)
- [Spring Boot 4.0 release notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Release-Notes) (modules, starters, and Jackson 3)
- [Spring Security reference](https://docs.spring.io/spring-security/reference/)
- [Spring Boot example](../../examples/spring-boot/README.md)

## Last reviewed

2026-12-08. Versions checked on that date; the example ran on Java 21.0.13 and 25.0.5 with Spring Boot 4.2.0. Review again at each Spring Boot minor release (May and November) and when a Spring Security or Tomcat advisory affects the example.
