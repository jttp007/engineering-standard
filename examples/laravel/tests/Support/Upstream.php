<?php

namespace Tests\Support;

use RuntimeException;

/**
 * A real HTTP server (php -S with several workers) standing in for the
 * exchange-rate service. The first path segment picks the behaviour, so a
 * test chooses it through the base URL: Upstream::url('rate-1.5').
 */
final class Upstream
{
    private static mixed $process = null;

    private static int $port = 0;

    public static function url(string $mode): string
    {
        self::start();

        return 'http://127.0.0.1:'.self::$port.'/'.$mode.'/';
    }

    /** @return list<string> request lines the upstream has seen since the last reset */
    public static function seen(): array
    {
        $file = self::logFile();

        return is_file($file) ? array_values(array_filter(explode("\n", (string) file_get_contents($file)))) : [];
    }

    public static function reset(): void
    {
        @unlink(self::logFile());
    }

    private static function logFile(): string
    {
        return sys_get_temp_dir().'/laravel-upstream-'.self::$port.'.log';
    }

    private static function start(): void
    {
        if (self::$process !== null) {
            return;
        }
        $socket = stream_socket_server('tcp://127.0.0.1:0');
        self::$port = (int) substr(strrchr(stream_socket_get_name($socket, false), ':'), 1);
        fclose($socket);
        $router = __DIR__.'/upstream-router.php';
        self::$process = proc_open([PHP_BINARY, '-S', '127.0.0.1:'.self::$port, $router], [
            0 => ['file', '/dev/null', 'r'], 1 => ['file', '/dev/null', 'w'], 2 => ['file', '/dev/null', 'w'],
        ], $pipes, null, ['PHP_CLI_SERVER_WORKERS' => '8', 'UPSTREAM_LOG' => self::logFile()]);
        register_shutdown_function(static function (): void {
            proc_terminate(self::$process);
        });
        $deadline = microtime(true) + 10;
        while (microtime(true) < $deadline) {
            $connection = @fsockopen('127.0.0.1', self::$port, $code, $message, 0.2);
            if ($connection !== false) {
                fclose($connection);

                return;
            }
            usleep(50_000);
        }
        throw new RuntimeException('upstream did not start');
    }
}
