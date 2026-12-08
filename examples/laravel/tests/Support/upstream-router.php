<?php

// Router for the php -S stand-in upstream: /{mode}/rates/{currency}.
$path = parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH);
file_put_contents((string) getenv('UPSTREAM_LOG'), sprintf("%s %s accept=%s encoding=%s\n", $_SERVER['REQUEST_METHOD'], $_SERVER['REQUEST_URI'],
    $_SERVER['HTTP_ACCEPT'] ?? '', $_SERVER['HTTP_ACCEPT_ENCODING'] ?? ''), FILE_APPEND | LOCK_EX);
[, $mode] = explode('/', $path) + [1 => ''];
header_remove('X-Powered-By');
header('Content-Type: application/json');

$json = fn (int $status, string $body) => [http_response_code($status), print $body];

match (true) {
    str_starts_with($mode, 'rate-') => $json(200, '{"rate":'.substr($mode, 5).'}'),
    str_starts_with($mode, 'status-') => $json((int) substr($mode, 7), '{"rate":1}'),
    str_starts_with($mode, 'raw-') => $json(200, base64_decode(strtr(substr($mode, 4), '-_', '+/'))),
    str_starts_with($mode, 'pad-') => $json(200, '{"rate":2'.str_repeat(' ', (int) substr($mode, 4) - 10).'}'),
    $mode === 'redirect' => [http_response_code(302), header('Location: /rate-9/rates/EUR')],
    $mode === 'gzip' => [header('Content-Encoding: gzip'), print gzencode('{"rate":2}')],
    $mode === 'hang' => [sleep(3), print '{"rate":1}'],
    $mode === 'partial' => (function (): void {
        header('Content-Length: 100');
        print '{"rate":';
        flush();
        sleep(3);
    })(),
    $mode === 'endless' => (function (): void {
        $chunk = str_repeat(' ', 4096);
        for ($i = 0; $i < 100000 && ! connection_aborted(); $i++) {
            print $chunk;
            flush();
        }
    })(),
    default => $json(404, '{}'),
};
