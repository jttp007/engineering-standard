---
id: technology.language.java
status: draft
owner: Java Standards Maintainer
last_reviewed: 2026-12-07
next_review: 2027-06-07
---
# Java

## Version context

- Status on 2026-12-07: **Java 25** is the current long-term-support (LTS) release (25.0.5; Oracle lists Premier Support to September 2030 and Extended Support to September 2033). **Java 27** is the current feature release (27.0.1), supported only until Java 28 ships in March 2027. Java 26 is no longer updated. Older LTS lines (21, 17) are still maintained by several vendors on their own schedules; check your vendor's dates before relying on one.
- Use the newest LTS for new services unless a dependency blocks it, and plan the move to each new LTS within a year of its release. Use non-LTS releases only if you can upgrade every six months. Set `maven.compiler.release` (or Gradle's `toolchain.languageVersion`) so code compiled on a newer JDK cannot call APIs missing from the target.
- Tested versions: Oracle JDK 25.0.5.1 with Maven 3.9.11, maven-compiler-plugin 3.14.1, maven-surefire-plugin 3.6.1, JUnit 6.1.3, and Jackson 3.3.0 in test scope (see [language examples](../../examples/languages/README.md)). CI also runs the tests on Eclipse Temurin 25.

## Recommended architecture and structure

- Organize by feature or bounded context (`billing`, `accounts`), not by technical layer alone. Use modules (Maven modules, Gradle subprojects, or JPMS where it adds value) to keep internal packages internal.
- Model data with `record`s, closed hierarchies with `sealed` interfaces, and handle them with pattern-matching `switch`, so the compiler reports a missing case. The example returns a sealed `Result` with `Ok` and `Failed` records instead of throwing for invalid input.
- Keep frameworks at the edges: domain logic should be plain classes that tests can construct without a container. Prefer constructor injection and immutable fields.

## Backend standards mapping

Apply the shared [backend baseline](../../04-backend/backend-baseline.md), [API design](../../04-backend/api-design.md), [data integration](../../04-backend/data-integration.md), [background processing](../../04-backend/background-processing.md), and [observability](../../04-backend/observability.md). Framework rules are in the [Spring Boot guide](../backend/spring-boot.md). Virtual threads (Java 21 and later) suit blocking I/O at high concurrency; size connection pools for the database, not for the number of threads, and keep `ThreadLocal` caches small.

## Conventions

- Compile with `-Xlint:all -Werror` (the example does) and run a static analyzer (Error Prone, SpotBugs, or Sonar). Format with one tool (google-java-format or Spotless) enforced in CI.
- Avoid `null` in APIs: return `Optional` from lookups (not from fields or parameters), use empty collections, and validate with `Objects.requireNonNull` at boundaries. Return immutable collections (`List.copyOf`, `List.of`); the example has a test that the error list cannot be modified.
- `String.length()` counts UTF-16 code units. Use `codePointCount` for user-visible limits; 80 emoji have `length() == 160`.
- `String.strip()` and `Character.isWhitespace` do **not** treat U+00A0 (no-break space) as whitespace, while JavaScript, Python, Go, Rust, and .NET do. The shared vectors caught this: the Java parser accepted `ada<NBSP>lovelace@example.com` and kept the spaces around `Ada`. It now uses the Unicode `\p{IsWhite_Space}` property.
- Integer arithmetic wraps silently; use `Math.addExact` and friends where sizes come from input (the example's limit uses `Math.addExact(max, 1)`). Use `BigDecimal` from strings for money. Use `java.time` types, never `Date` or `Calendar`, and store instants in UTC.
- Catch specific exceptions, keep the cause (`new X("msg", e)`), and never swallow `InterruptedException`: restore the flag with `Thread.currentThread().interrupt()`.

## Dependencies and security

- Commit the build wrapper (`mvnw` or `gradlew` with its checksum). Pin plugin versions, use a BOM for aligned libraries, enable Gradle dependency locking or the Maven Enforcer plugin, and scan with OWASP Dependency-Check or an equivalent SCA tool. Keep test-only libraries in `test` scope; the example's production code has no dependencies.
- Never deserialize untrusted data with Java serialization (`ObjectInputStream`); if you must, set an `ObjectInputFilter`. Do not enable Jackson polymorphic default typing. Disable external entities and DTDs in XML parsers (XXE).
- Use `PreparedStatement` or your framework's bind parameters for every query ([database baseline](../../05-databases/database-baseline.md)). Use `SecureRandom` for tokens and `MessageDigest.isEqual` for constant-time comparison.
- Bound every read of untrusted input. `InputStream.readAllBytes()` has no limit; the example's `readAtMost` uses `readNBytes(max + 1)`, and a mutation to `readAllBytes` ran out of memory on an endless stream in the test.
- Set connect and read timeouts on every client (`HttpClient.newBuilder().connectTimeout(...)` plus a per-request `timeout`).

## Testing and performance

- JUnit 6 (requires Java 17 or later) with `@ParameterizedTest` for table-driven cases; the example feeds all 28 shared vectors through one parameterized test. Use Testcontainers for real databases and brokers rather than in-memory substitutes.
- Write tests that can fail: the example's UTF-16 length mutation and the `readAllBytes` mutation both failed tests. Mutation tools such as PIT automate this.
- Profile with Java Flight Recorder and JDK Mission Control before tuning; benchmark with JMH, not hand-written loops. G1 is the default collector; consider generational ZGC for low-pause, large-heap services. In containers, the JVM reads cgroup limits; set `-XX:MaxRAMPercentage` instead of a fixed `-Xmx` when memory limits vary.

## Deployment and anti-patterns

- Ship a reproducible artifact (`project.build.outputTimestamp` is set in the example) on a JRE or `jlink` runtime image, as a non-root user. Consider the ahead-of-time class loading cache (JDK 24 and later) or CDS to cut start-up time. Handle `SIGTERM` with graceful shutdown and expose health checks.
- Anti-patterns: catching `Exception` and continuing; `null` as a normal return value; mutable statics; `String.length()` for user-visible limits; `strip()` as if it were Unicode-aware; `readAllBytes` on network input; Java serialization of untrusted data; string-built SQL; clients without timeouts; unpinned plugins.

## Production readiness

- [ ] LTS JDK in support; `release` target set; build wrapper and plugin versions pinned.
- [ ] Compiler warnings are errors; static analysis and dependency scanning pass in CI.
- [ ] No Java serialization of untrusted data; XML parsers hardened; SQL parameterized.
- [ ] Every input stream bounded and every client call has timeouts.
- [ ] Container-aware memory settings, graceful shutdown, health checks, and JFR available in production.

## Implementation example

```java
public sealed interface Result {
    record Ok(CreateUser value) implements Result {}
    record Failed(List<FieldError> errors) implements Result {}
}

// Unicode White_Space. String.strip() and Character.isWhitespace() exclude U+00A0 NO-BREAK SPACE.
private static final Pattern EDGE_SPACE = Pattern.compile("^\\p{IsWhite_Space}+|\\p{IsWhite_Space}+$");

public static byte[] readAtMost(InputStream in, int max) throws IOException {
    byte[] data = in.readNBytes(Math.addExact(max, 1)); // one extra byte tells "exactly max" from "too large"
    if (data.length > max) throw new IOException("input too large");
    return data;
}
```

The parser and bounded reader are in [`examples/languages/java`](../../examples/languages/README.md): 34 tests pass on JDK 25. Counting UTF-16 units, using `strip()`, and replacing `readNBytes` with `readAllBytes` each failed a test.

## References

- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) and [OpenJDK JDK 25](https://openjdk.org/projects/jdk/25/); checked 2026-12-07.
- [Java SE 25 API: String.strip](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html) and [Pattern (Unicode properties)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/regex/Pattern.html).
- [Secure Coding Guidelines for Java SE](https://www.oracle.com/java/technologies/javase/seccodeguide.html).
- [OWASP Deserialization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html) and [XXE Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html).
- [JUnit User Guide](https://docs.junit.org/current/user-guide/) and [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/).
- Maven Central data for JUnit, Jackson, and the Maven plugins, read 2026-12-07.
- Executable evidence: [language examples](../../examples/languages/README.md).

## Last reviewed

2026-12-07
