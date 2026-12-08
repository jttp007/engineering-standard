<?php

namespace App\Http\Middleware;

use Closure;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Context;
use Symfony\Component\HttpFoundation\Response;

/** Reuses a safe inbound X-Request-Id or makes one; every log entry carries it. */
final class RequestId
{
    public const HEADER = 'X-Request-Id';

    public function handle(Request $request, Closure $next): Response
    {
        $inbound = $request->headers->all(strtolower(self::HEADER));
        $id = count($inbound) === 1 && is_string($inbound[0]) && preg_match('/^[A-Za-z0-9._-]{1,64}$/D', $inbound[0]) === 1
            ? $inbound[0]
            : bin2hex(random_bytes(16));
        // Context values are added to the "extra" of every log record.
        Context::add('requestId', $id);
        $response = $next($request);
        $response->headers->set(self::HEADER, $id);

        return $response;
    }
}
