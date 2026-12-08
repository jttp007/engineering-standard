<?php

namespace App\Providers;

use App\Projects\ProjectsConfig;
use App\Rates\RatesClient;
use Illuminate\Cache\RateLimiting\Limit;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Http\Client\Factory;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\RateLimiter;
use Illuminate\Support\ServiceProvider;
use RuntimeException;

final class AppServiceProvider extends ServiceProvider
{
    public function register(): void
    {
        $this->app->bind(RatesClient::class, fn ($app) => new RatesClient(
            $app->make(Factory::class),
            (string) config('projects.rates_url'),
            (float) config('projects.upstream_timeout'),
        ));
    }

    public function boot(): void
    {
        $problems = ProjectsConfig::problems((array) config('projects'));
        if ($problems !== []) {
            throw new RuntimeException('Invalid configuration: '.implode(' ', $problems));
        }

        // Throw instead of silently dropping attributes that are not fillable,
        // lazy loading relations, or reading attributes that were not selected.
        Model::shouldBeStrict();

        // Per tenant. The 429 is a ThrottleRequestsException, which the
        // exception renderer turns into a problem with Retry-After.
        RateLimiter::for('api', fn (Request $request) => Limit::perMinute((int) config('projects.requests_per_minute'))
            ->by($request->attributes->get('identity')?->tenantId ?? 'anonymous'));
    }
}
