<?php

use App\Http\Middleware\AccessLog;
use App\Http\Middleware\AuthenticateToken;
use App\Http\Middleware\RequestId;
use App\Http\Middleware\SecurityHeaders;
use App\Projects\Problems;
use Illuminate\Foundation\Application;
use Illuminate\Foundation\Configuration\Exceptions;
use Illuminate\Foundation\Configuration\Middleware;
use Illuminate\Http\Request;
use Illuminate\Routing\Middleware\ThrottleRequests;

return Application::configure(basePath: dirname(__DIR__))
    ->withRouting(
        api: __DIR__.'/../routes/api.php',
        commands: __DIR__.'/../routes/console.php',
        apiPrefix: '',
    )
    ->withMiddleware(function (Middleware $middleware): void {
        // Outermost, so every response (errors included) gets a request ID
        // and the security headers, and the access log sees the final status.
        $middleware->prepend([RequestId::class, SecurityHeaders::class, AccessLog::class]);

        // Deny by default: every route in the group needs a token unless it
        // removes the middleware explicitly. Authentication runs before the
        // rate limiter, so anonymous requests do not use a tenant's quota.
        $middleware->group('api', [
            AuthenticateToken::class,
            ThrottleRequests::using('api'),
        ]);
    })
    ->withExceptions(function (Exceptions $exceptions): void {
        // One renderer for everything, whatever APP_DEBUG says: problem
        // details with fixed titles, never an exception message or trace.
        $exceptions->render(fn (Throwable $e, Request $request) => Problems::fromThrowable($e));
    })
    ->create();
