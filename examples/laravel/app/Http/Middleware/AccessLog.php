<?php

namespace App\Http\Middleware;

use Closure;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Log;
use Symfony\Component\HttpFoundation\Response;

/** One line per request with the route pattern, never the URL or its query. */
final class AccessLog
{
    public function handle(Request $request, Closure $next): Response
    {
        $started = hrtime(true);
        $response = $next($request);
        $route = $request->route();
        Log::info(sprintf('request %s %s %d %d', $request->getMethod(),
            $route === null ? '(none)' : '/'.ltrim($route->uri(), '/'),
            $response->getStatusCode(), intdiv(hrtime(true) - $started, 1_000_000)));

        return $response;
    }
}
