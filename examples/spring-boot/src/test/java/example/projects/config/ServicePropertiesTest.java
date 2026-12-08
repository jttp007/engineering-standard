package example.projects.config;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.stream.Collectors;
import java.util.stream.IntStream;
import org.junit.jupiter.api.Test;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.boot.validation.autoconfigure.ValidationAutoConfiguration;
import org.springframework.context.annotation.Configuration;

class ServicePropertiesTest {

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(ServiceProperties.class)
    static class Config {}

    private static final String ENTRY = "tenant-a:alice:" + "a".repeat(64);

    private final ApplicationContextRunner runner = new ApplicationContextRunner()
            .withConfiguration(AutoConfigurations.of(ValidationAutoConfiguration.class))
            .withUserConfiguration(Config.class)
            .withPropertyValues("service.rates-url=https://rates.example/v1/", "service.api-tokens=" + ENTRY,
                    "service.upstream-timeout=2s", "service.body-limit-bytes=16384");

    private void assertValid(String... properties) {
        runner.withPropertyValues(properties).run(context -> assertThat(context).hasNotFailed());
    }

    private void assertInvalid(String... properties) {
        runner.withPropertyValues(properties).run(context -> assertThat(context).hasFailed());
    }

    @Test
    void theDefaultsAreValid() {
        runner.run(context -> {
            assertThat(context).hasNotFailed();
            var properties = context.getBean(ServiceProperties.class);
            assertThat(properties.apiTokens()).containsExactly(ENTRY);
            assertThat(properties.upstreamTimeout()).hasSeconds(2);
        });
    }

    @Test
    void plainHttpIsAllowedOnlyForLoopback() {
        assertValid("service.rates-url=http://127.0.0.1:9000/");
        assertValid("service.rates-url=http://localhost:9000/");
        assertValid("service.rates-url=http://[::1]:9000/");
        assertInvalid("service.rates-url=http://rates.example/");
        assertInvalid("service.rates-url=http://127.0.0.1.nip.io/");
        assertInvalid("service.rates-url=ftp://rates.example/");
        assertInvalid("service.rates-url=/relative");
    }

    @Test
    void credentialsQueriesAndFragmentsAreRefused() {
        assertInvalid("service.rates-url=https://user:pw@rates.example/");
        assertInvalid("service.rates-url=https://rates.example/?key=v");
        assertInvalid("service.rates-url=https://rates.example/#x");
    }

    @Test
    void tokensMustBeDigestsAndBounded() {
        assertInvalid("service.api-tokens=");
        assertInvalid("service.api-tokens=raw-token-value-0123456789");
        assertInvalid("service.api-tokens=tenant-a:alice:" + "A".repeat(64));
        assertInvalid("service.api-tokens=Tenant:alice:" + "a".repeat(64));
        String thousand = IntStream.range(0, 1000).mapToObj(i -> "t:u:%064x".formatted(i)).collect(Collectors.joining(","));
        assertValid("service.api-tokens=" + thousand);
        assertInvalid("service.api-tokens=" + thousand + ",t:u:" + "f".repeat(64));
    }

    @Test
    void rangesAreEnforced() {
        assertValid("service.upstream-timeout=50ms", "service.body-limit-bytes=1");
        assertValid("service.upstream-timeout=30s", "service.body-limit-bytes=1048576");
        assertInvalid("service.upstream-timeout=49ms");
        assertInvalid("service.upstream-timeout=31s");
        assertInvalid("service.body-limit-bytes=0");
        assertInvalid("service.body-limit-bytes=1048577");
    }
}
