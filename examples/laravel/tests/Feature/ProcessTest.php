<?php

namespace Tests\Feature;

use PHPUnit\Framework\TestCase;

/**
 * The application behind a real PHP web server (php -S) and the artisan
 * command line, in child processes with production settings.
 */
final class ProcessTest extends TestCase
{
    private static string $database;

    /** @var array<string, string> */
    private static array $env;

    private static mixed $server = null;

    private static int $port;

    private static string $serverLog;

    public static function setUpBeforeClass(): void
    {
        self::$database = tempnam(sys_get_temp_dir(), 'laravel-db-');
        self::$serverLog = tempnam(sys_get_temp_dir(), 'laravel-server-');
        self::$env = [
            'APP_ENV' => 'production', 'APP_DEBUG' => 'false', 'DB_CONNECTION' => 'sqlite', 'DB_DATABASE' => self::$database,
            'CACHE_STORE' => 'array', 'LOG_CHANNEL' => 'stderr', 'LOG_STDERR_FORMATTER' => 'Monolog\Formatter\JsonFormatter',
            'PROJECTS_RATES_URL' => 'https://rates.example/', 'PATH' => (string) getenv('PATH'),
        ];
        [$code] = self::artisan(['migrate', '--force']);
        self::assertSame(0, $code);
    }

    public static function tearDownAfterClass(): void
    {
        if (self::$server !== null) {
            proc_terminate(self::$server);
        }
        @unlink(self::$database);
        @unlink(self::$serverLog);
    }

    /** @return array{0: int, 1: string, 2: string} exit code, stdout, stderr */
    private static function artisan(array $args, array $env = []): array
    {
        $process = proc_open([PHP_BINARY, 'artisan', ...$args], [1 => ['pipe', 'w'], 2 => ['pipe', 'w']], $pipes, dirname(__DIR__, 2), $env + self::$env);
        $out = stream_get_contents($pipes[1]);
        $err = stream_get_contents($pipes[2]);

        return [proc_close($process), (string) $out, (string) $err];
    }

    private static function startServer(array $env = []): void
    {
        $socket = stream_socket_server('tcp://127.0.0.1:0');
        self::$port = (int) substr(strrchr(stream_socket_get_name($socket, false), ':'), 1);
        fclose($socket);
        file_put_contents(self::$serverLog, '');
        $root = dirname(__DIR__, 2);
        self::$server = proc_open([PHP_BINARY, '-S', '127.0.0.1:'.self::$port, '-t', "$root/public", "$root/public/index.php"],
            [0 => ['file', '/dev/null', 'r'], 1 => ['file', self::$serverLog, 'a'], 2 => ['file', self::$serverLog, 'a']], $pipes, $root,
            $env + self::$env + ['PHP_CLI_SERVER_WORKERS' => '2']);
        for ($i = 0; $i < 100; $i++) {
            if (($c = @fsockopen('127.0.0.1', self::$port, $e, $m, 0.2)) !== false) {
                fclose($c);

                return;
            }
            usleep(50_000);
        }
        self::fail('server did not start');
    }

    private static function stopServer(): void
    {
        proc_terminate(self::$server);
        proc_close(self::$server);
        self::$server = null;
    }

    /** @return array{0: string, 1: string} head and body */
    private static function http(string $request, float $timeout = 5): array
    {
        $socket = stream_socket_client('tcp://127.0.0.1:'.self::$port, $code, $message, 2);
        stream_set_timeout($socket, (int) ceil($timeout));
        fwrite($socket, $request);
        $response = (string) stream_get_contents($socket);
        fclose($socket);
        $parts = explode("\r\n\r\n", $response, 2);

        return [$parts[0], $parts[1] ?? ''];
    }

    public function test_requests_through_a_real_server_with_json_logs(): void
    {
        [$code, $token] = self::artisan(['projects:token', 'tenant-a', 'alice']);
        $this->assertSame(0, $code);
        $token = trim($token);
        $this->assertMatchesRegularExpression('/^[A-Za-z0-9_-]{43}$/D', $token);
        self::startServer();
        try {
            $body = '{"name":"Apollo","budgetCents":100}';
            [$head, $created] = self::http("POST /projects HTTP/1.1\r\nHost: x\r\nConnection: close\r\nAuthorization: Bearer $token\r\n"
                ."Content-Type: application/json\r\nContent-Length: ".strlen($body)."\r\nX-Request-Id: process-1\r\n\r\n$body");
            $this->assertStringStartsWith('HTTP/1.1 201', $head);
            $this->assertStringNotContainsStringIgnoringCase('X-Powered-By', $head);
            $this->assertStringContainsString("Content-Security-Policy: default-src 'none'", $head);
            $id = json_decode($created, true)['id'];

            [$head] = self::http("GET /projects/$id HTTP/1.1\r\nHost: x\r\nConnection: close\r\nAuthorization: Bearer $token\r\n\r\n");
            $this->assertStringStartsWith('HTTP/1.1 200', $head);

            // PHP reads the whole declared body before the application runs:
            // a client that declares more than it sends holds a worker.
            $started = microtime(true);
            [$head] = self::http("POST /projects HTTP/1.1\r\nHost: x\r\nConnection: close\r\nContent-Type: application/json\r\nContent-Length: 100000\r\n\r\n{}", 1.5);
            $this->assertSame('', $head);
            $this->assertGreaterThan(1.4, microtime(true) - $started);
        } finally {
            self::stopServer();
        }
        $lines = array_values(array_filter(array_map(fn ($l) => json_decode($l, true), explode("\n", (string) file_get_contents(self::$serverLog)))));
        $access = array_values(array_filter($lines, fn ($l) => str_starts_with($l['message'] ?? '', 'request POST /projects 201')));
        $this->assertCount(1, $access, (string) file_get_contents(self::$serverLog));
        $this->assertSame('process-1', $access[0]['extra']['requestId']);
        $this->assertSame('INFO', $access[0]['level_name']);
        $this->assertStringNotContainsString($token, (string) file_get_contents(self::$serverLog));
    }

    public function test_invalid_configuration_stops_the_application_naming_the_settings_but_not_their_values(): void
    {
        $bad = ['PROJECTS_RATES_URL' => 'https://user:SECRET-PASSWORD@rates.example/', 'PROJECTS_BODY_LIMIT' => 'SECRET-LIMIT'];
        [$code, $out, $err] = self::artisan(['route:list'], $bad);
        $this->assertNotSame(0, $code);
        $this->assertStringContainsString('PROJECTS_RATES_URL', $out.$err);
        $this->assertStringContainsString('PROJECTS_BODY_LIMIT', $out.$err);
        $this->assertStringNotContainsString('SECRET', $out.$err);

        self::startServer($bad);
        try {
            [$head, $body] = self::http("GET /livez HTTP/1.1\r\nHost: x\r\nConnection: close\r\n\r\n");
        } finally {
            self::stopServer();
        }
        // The failure happens while the application boots, before any
        // middleware: still a problem, but without the security headers, and
        // PHP's X-Powered-By is back (turn expose_php off in php.ini).
        $this->assertMatchesRegularExpression('#^HTTP/1\.[01] 500 #', $head);
        $this->assertStringContainsString('Content-Type: application/problem+json', $head);
        $this->assertStringContainsString('X-Powered-By: PHP/', $head);
        $this->assertStringNotContainsString('SECRET', $head.$body);
        $this->assertStringNotContainsString('PROJECTS_', $body);
        $this->assertStringNotContainsString('SECRET', (string) file_get_contents(self::$serverLog));
    }
}
