<?php

namespace Tests\Unit;

use App\Projects\ProjectsConfig;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;

final class ProjectsConfigTest extends TestCase
{
    private const SECRET = 'SECRET-value-123';

    private static function valid(array $overrides = []): array
    {
        return $overrides + ['rates_url' => 'https://rates.example/v1/', 'upstream_timeout' => '2', 'body_limit' => '16384', 'requests_per_minute' => '600'];
    }

    public function test_a_valid_configuration_passes(): void
    {
        $this->assertSame([], ProjectsConfig::problems(self::valid()));
    }

    public static function urls(): array
    {
        return [
            ['https://rates.example/', true],
            ['http://127.0.0.1:8080/', true],
            ['http://[::1]:8080/', true],
            ['http://localhost/', true],
            ['http://rates.example/', false],
            ['https://user:'.self::SECRET.'@rates.example/', false],
            ['https://rates.example/?key='.self::SECRET, false],
            ['https://rates.example/#'.self::SECRET, false],
            ['ftp://rates.example/'.self::SECRET, false],
            ['rates.example/'.self::SECRET, false],
            [null, false],
        ];
    }

    #[DataProvider('urls')]
    public function test_rates_url_is_https_or_loopback_without_credentials(?string $url, bool $ok): void
    {
        $problems = ProjectsConfig::problems(self::valid(['rates_url' => $url]));
        if ($ok) {
            $this->assertSame([], $problems);

            return;
        }
        $this->assertSame(['PROJECTS_RATES_URL must use https (http only for loopback) and carry no credentials, query, or fragment.'], $problems);
    }

    public static function numbers(): array
    {
        return [
            ['upstream_timeout', '0.05', true], ['upstream_timeout', '0.049', false], ['upstream_timeout', '30', true],
            ['upstream_timeout', '30.01', false], ['upstream_timeout', 'abc', false],
            ['body_limit', '1', true], ['body_limit', '0', false], ['body_limit', '1048576', true], ['body_limit', '1048577', false], ['body_limit', '1.5', false],
            ['requests_per_minute', '1', true], ['requests_per_minute', '0', false], ['requests_per_minute', '100000', true], ['requests_per_minute', '100001', false],
            ['upstream_timeout', self::SECRET, false], ['body_limit', self::SECRET, false], ['requests_per_minute', self::SECRET, false],
        ];
    }

    #[DataProvider('numbers')]
    public function test_numbers_are_bounded(string $key, string $value, bool $ok): void
    {
        $problems = ProjectsConfig::problems(self::valid([$key => $value]));
        $this->assertCount($ok ? 0 : 1, $problems);
        foreach ($problems as $problem) {
            $this->assertStringStartsWith('PROJECTS_'.strtoupper($key).' must be', $problem);
            $this->assertStringNotContainsString(self::SECRET, $problem);
        }
    }

    public function test_every_problem_is_reported_at_once(): void
    {
        $this->assertCount(4, ProjectsConfig::problems([]));
    }
}
