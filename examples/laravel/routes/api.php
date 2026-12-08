<?php

use App\Http\Controllers\ProbeController;
use App\Http\Controllers\ProjectController;
use App\Http\Middleware\AuthenticateToken;
use Illuminate\Routing\Middleware\ThrottleRequests;
use Illuminate\Support\Facades\Route;

// The only public routes. Everything else in this file needs a token.
Route::withoutMiddleware([AuthenticateToken::class, ThrottleRequests::class])->group(function (): void {
    Route::get('/livez', [ProbeController::class, 'live']);
    Route::get('/readyz', [ProbeController::class, 'ready']);
});

Route::post('/projects', [ProjectController::class, 'store']);
Route::get('/projects/{id}', [ProjectController::class, 'show']);
Route::get('/projects/{id}/budget', [ProjectController::class, 'budget']);
