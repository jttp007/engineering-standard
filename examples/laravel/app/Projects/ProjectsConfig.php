<?php

namespace App\Projects;

/**
 * Checked at boot. The messages name the environment variable and never
 * include its value: a URL with a password stays out of the logs.
 */
final class ProjectsConfig
{
    /**
     * @param  array<string, mixed>  $config
     * @return list<string>
     */
    public static function problems(array $config): array
    {
        $problems = [];
        if (! self::ratesUrlAllowed($config['rates_url'] ?? null)) {
            $problems[] = 'PROJECTS_RATES_URL must use https (http only for loopback) and carry no credentials, query, or fragment.';
        }
        $timeout = filter_var($config['upstream_timeout'] ?? null, FILTER_VALIDATE_FLOAT);
        if ($timeout === false || $timeout < 0.05 || $timeout > 30) {
            $problems[] = 'PROJECTS_UPSTREAM_TIMEOUT must be a number of seconds between 0.05 and 30.';
        }
        $limit = filter_var($config['body_limit'] ?? null, FILTER_VALIDATE_INT, ['options' => ['min_range' => 1, 'max_range' => 1048576]]);
        if ($limit === false) {
            $problems[] = 'PROJECTS_BODY_LIMIT must be an integer between 1 and 1048576.';
        }
        $rate = filter_var($config['requests_per_minute'] ?? null, FILTER_VALIDATE_INT, ['options' => ['min_range' => 1, 'max_range' => 100000]]);
        if ($rate === false) {
            $problems[] = 'PROJECTS_REQUESTS_PER_MINUTE must be an integer between 1 and 100000.';
        }

        return $problems;
    }

    private static function ratesUrlAllowed(mixed $url): bool
    {
        if (! is_string($url) || filter_var($url, FILTER_VALIDATE_URL) === false) {
            return false;
        }
        $parts = parse_url($url);
        if ($parts === false || isset($parts['user']) || isset($parts['pass']) || isset($parts['query']) || isset($parts['fragment'])) {
            return false;
        }

        return match (strtolower($parts['scheme'] ?? '')) {
            'https' => true,
            'http' => in_array(strtolower($parts['host'] ?? ''), ['127.0.0.1', '[::1]', 'localhost'], true),
            default => false,
        };
    }
}
