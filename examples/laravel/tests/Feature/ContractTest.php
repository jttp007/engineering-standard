<?php

namespace Tests\Feature;

use App\Http\Middleware\AuthenticateToken;
use Illuminate\Contracts\Http\Kernel;
use Illuminate\Routing\Route;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Route as Router;
use Monolog\Level;
use Monolog\LogRecord;
use Tests\Support\Upstream;
use Tests\TestCase;

final class ContractTest extends TestCase
{
    private const WELL_FORMED_ID = '0199a1b2-c3d4-7e5f-8a9b-0c1d2e3f4a5b';

    private const PUBLIC = ['GET /livez', 'GET /readyz'];

    public function test_probes_are_public(): void
    {
        $this->send('GET', '/livez')->assertOk()->assertExactJson(['status' => 'ok']);
        $this->send('GET', '/readyz')->assertOk()->assertExactJson(['status' => 'ready']);
    }

    public function test_every_route_outside_the_public_list_requires_a_token(): void
    {
        // The HTTP kernel registers the middleware groups with the router.
        $this->app->make(Kernel::class);
        $routes = collect(Router::getRoutes()->getRoutes());
        $this->assertNotEmpty($routes);
        foreach ($routes as $route) {
            /** @var Route $route */
            $name = $route->methods()[0].' /'.ltrim($route->uri(), '/');
            $protected = in_array(AuthenticateToken::class, Router::gatherRouteMiddleware($route), true);
            $this->assertSame(! in_array($name, self::PUBLIC, true), $protected, $name);
            if ($protected) {
                $this->assertProblem($this->send($route->methods()[0], '/'.str_replace(['{id}'], [self::WELL_FORMED_ID], $route->uri())), 401);
            }
        }
        // Unlike ASP.NET Core's fallback policy, an unmatched path is a 404
        // before any route middleware runs.
        $this->assertProblem($this->send('GET', '/nope'), 404);
    }

    public function test_unauthorized_is_a_problem_with_a_bearer_challenge(): void
    {
        foreach ([[], ['Authorization' => 'Bearer wrong-token-0123456789'], ['Authorization' => 'Basic '.base64_encode('user:pass')],
            ['Authorization' => 'Bearer short'], ['Authorization' => 'Bearer '.self::TOKEN_A.' extra'], ['Authorization' => 'bearer '.self::TOKEN_A],
            ['Authorization' => 'Bearer '.self::TOKEN_A."\n"]] as $headers) {
            $response = $this->send('GET', '/projects/'.self::WELL_FORMED_ID, null, $headers);
            $this->assertProblem($response, 401);
            $this->assertSame('Bearer realm="api"', $response->headers->get('WWW-Authenticate'));
        }
    }

    public function test_create_returns_location_and_only_public_fields(): void
    {
        $response = $this->send('POST', '/projects', '{"name":"  Apollo  ","budgetCents":100}', [], self::TOKEN_A);
        $response->assertStatus(201);
        $id = $response->json('id');
        $this->assertMatchesRegularExpression('/^[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/D', $id);
        $this->assertSame('/projects/'.$id, $response->headers->get('Location'));
        $this->assertSame(['id' => $id, 'name' => 'Apollo', 'budgetCents' => 100], $response->json());
        $this->assertSame(['id' => $id, 'name' => 'Apollo', 'budgetCents' => 100], $this->send('GET', '/projects/'.$id, null, [], self::TOKEN_A2)->json());
        $this->assertSame(['tenant-a', 'alice'], array_values((array) DB::table('projects')->select('tenant_id', 'created_by')->first()));
    }

    public function test_create_rejects_what_the_schema_does_not_allow(): void
    {
        foreach ([
            '{"name":"x"}' => ['/budgetCents'],
            '{"name":"x","budgetCents":"5"}' => ['/budgetCents'],
            '{"name":"x","budgetCents":1,"tenant_id":"tenant-b"}' => ['/tenant_id'],
            '{"name":"x","budgetCents":1,"tenantId":"tenant-b"}' => ['/tenantId'],
            '{"NAME":"x","budgetCents":1}' => ['/NAME'],
            '[]' => [''],
            'null' => [''],
        ] as $body => $pointers) {
            $problem = $this->assertProblem($this->send('POST', '/projects', $body, [], self::TOKEN_A), 422);
            $this->assertSame($pointers, array_column($problem['errors'], 'pointer'), $body);
        }
        $this->assertSame(0, DB::table('projects')->count());
    }

    public function test_errors_never_echo_the_submitted_value(): void
    {
        $response = $this->send('POST', '/projects', '{"name":"'.str_repeat('<script>', 20).'","budgetCents":"SECRET"}', [], self::TOKEN_A);
        $this->assertProblem($response, 422);
        $this->assertStringNotContainsString('script', (string) $response->getContent());
        $this->assertStringNotContainsString('SECRET', (string) $response->getContent());
    }

    public function test_malformed_json_and_duplicate_names_are_a_bad_request(): void
    {
        foreach (['', '{', '{"name":"x","budgetCents":1} {}', '{"name":"x","name":"y","budgetCents":1}', "{\"name\":\"\xC3\x28\",\"budgetCents\":1}"] as $body) {
            $this->assertProblem($this->send('POST', '/projects', $body, [], self::TOKEN_A), 400);
        }
    }

    public function test_bodies_over_the_limit_are_413_and_anonymous_is_refused_first(): void
    {
        $big = '{"name":"'.str_repeat('x', 1100).'","budgetCents":1}';
        $this->assertProblem($this->send('POST', '/projects', $big, [], self::TOKEN_A), 413);
        $this->assertProblem($this->send('POST', '/projects', '{"name":"x","budgetCents":1}', ['Content-Length' => '5000'], self::TOKEN_A), 413);
        $exact = '{"name":"'.str_repeat('x', 100).'","budgetCents":1}';
        $exact .= str_repeat(' ', 1024 - strlen($exact));
        $this->send('POST', '/projects', $exact, [], self::TOKEN_A)->assertStatus(201);
        $this->assertProblem($this->send('POST', '/projects', $exact.' ', [], self::TOKEN_A), 413);
        $this->assertProblem($this->send('POST', '/projects', $big), 401);
        // No Content-Length (a chunked body): the length read is checked.
        $this->assertProblem($this->call('POST', '/projects', [], [], [],
            ['CONTENT_TYPE' => 'application/json', 'HTTP_AUTHORIZATION' => 'Bearer '.self::TOKEN_A], $big), 413);
    }

    public function test_only_uncompressed_json_is_accepted(): void
    {
        $body = '{"name":"x","budgetCents":1}';
        foreach (['text/plain', 'application/json-seq', 'application/merge-patch+json', 'application/vnd.api+json', 'application/x-www-form-urlencoded'] as $type) {
            $this->assertProblem($this->send('POST', '/projects', $body, ['Content-Type' => $type], self::TOKEN_A), 415);
        }
        $this->assertProblem($this->send('POST', '/projects', gzencode($body), ['Content-Encoding' => 'gzip'], self::TOKEN_A), 415);
        $this->send('POST', '/projects', $body, ['Content-Type' => 'Application/JSON; charset=utf-8'], self::TOKEN_A)->assertStatus(201);
        $this->send('POST', '/projects', $body, ['Content-Encoding' => 'identity'], self::TOKEN_A)->assertStatus(201);
    }

    public function test_not_found_looks_the_same_for_other_tenants_missing_and_malformed_ids(): void
    {
        $id = $this->createProject(self::TOKEN_A);
        $bodies = [];
        foreach (["/projects/$id", '/projects/'.self::WELL_FORMED_ID, '/projects/not-a-uuid', '/projects/'.strtoupper($id), "/projects/$id/budget?currency=EUR", "/projects/$id/budget?currency=bad"] as $path) {
            $problem = $this->assertProblem($this->send('GET', $path, null, ['X-Request-Id' => 'same'], self::TOKEN_B), 404);
            $bodies[] = $problem;
        }
        $this->assertCount(1, array_unique(array_map('json_encode', $bodies)));
    }

    public function test_unknown_routes_and_methods_are_problems(): void
    {
        $this->assertProblem($this->send('GET', '/nope', null, [], self::TOKEN_A), 404);
        $response = $this->send('DELETE', '/livez');
        $this->assertProblem($response, 405);
        $this->assertSame('GET, HEAD', $response->headers->get('Allow'));
    }

    public function test_security_headers_on_success_and_errors(): void
    {
        foreach ([$this->send('GET', '/livez'), $this->send('GET', '/projects/x'), $this->send('GET', '/nope'), $this->send('POST', '/projects', '{', [], self::TOKEN_A)] as $response) {
            $this->assertSame("default-src 'none'; frame-ancestors 'none'", $response->headers->get('Content-Security-Policy'));
            $this->assertSame('nosniff', $response->headers->get('X-Content-Type-Options'));
            $this->assertSame('DENY', $response->headers->get('X-Frame-Options'));
            $this->assertSame('no-referrer', $response->headers->get('Referrer-Policy'));
            $this->assertStringContainsString('no-store', (string) $response->headers->get('Cache-Control'));
            $this->assertNull($response->headers->get('Set-Cookie'));
        }
    }

    public function test_request_id_is_reused_only_when_safe(): void
    {
        $response = $this->send('GET', '/projects/x', null, ['X-Request-Id' => 'abc-123'], self::TOKEN_A);
        $this->assertSame('abc-123', $response->headers->get('X-Request-Id'));
        $this->assertSame('abc-123', $this->assertProblem($response, 404)['requestId']);
        foreach (['has space', str_repeat('a', 65), '<script>', ''] as $unsafe) {
            $id = $this->send('GET', '/livez', null, ['X-Request-Id' => $unsafe])->headers->get('X-Request-Id');
            $this->assertMatchesRegularExpression('/^[0-9a-f]{32}$/D', $id);
        }
    }

    public function test_budget_query_is_strict(): void
    {
        $id = $this->createProject(self::TOKEN_A);
        foreach (['' => ['/currency'], '?currency=USD' => ['/currency'], '?currency=eur' => ['/currency'],
            '?currency=EUR&currency=GBP' => ['/currency'], '?currency[]=EUR' => ['/currency', '/currency[]'],
            '?currency=EUR&debug=1' => ['/debug']] as $query => $pointers) {
            $problem = $this->assertProblem($this->send('GET', "/projects/$id/budget$query", null, [], self::TOKEN_A), 422);
            $this->assertSame($pointers, array_column($problem['errors'], 'pointer'), $query);
        }
    }

    public function test_budget_is_converted_in_decimal(): void
    {
        config(['projects.rates_url' => Upstream::url('rate-1.005')]);
        $id = $this->createProject(self::TOKEN_A, 'Apollo', 100);
        $this->send('GET', "/projects/$id/budget?currency=EUR", null, [], self::TOKEN_A)
            ->assertOk()->assertExactJson(['currency' => 'EUR', 'amountMinor' => 101]);
    }

    public function test_an_upstream_that_never_answers_is_504_after_the_deadline(): void
    {
        config(['projects.rates_url' => Upstream::url('hang'), 'projects.upstream_timeout' => '0.3']);
        $id = $this->createProject(self::TOKEN_A);
        $started = microtime(true);
        $this->assertProblem($this->send('GET', "/projects/$id/budget?currency=EUR", null, [], self::TOKEN_A), 504);
        $this->assertLessThan(2, microtime(true) - $started);
        $this->assertCount(1, $this->logsContaining('upstream timeout'));
    }

    public function test_upstream_failures_are_502_and_logged_but_not_quoted(): void
    {
        $id = $this->createProject(self::TOKEN_A);
        foreach (['status-500' => 'upstream answered 500', 'redirect' => 'upstream answered 302',
            'raw-'.rtrim(strtr(base64_encode('{"error":"SECRET"}'), '+/', '-_'), '=') => 'upstream response did not match the contract',
            'pad-20000' => 'upstream response too large'] as $mode => $reason) {
            config(['projects.rates_url' => Upstream::url($mode)]);
            $response = $this->send('GET', "/projects/$id/budget?currency=EUR", null, [], self::TOKEN_A);
            $this->assertProblem($response, 502);
            $this->assertStringNotContainsString('SECRET', (string) $response->getContent());
            $log = $this->logsContaining("upstream error: $reason");
            $this->assertCount(1, $log, $mode);
            $this->assertSame(Level::Warning, $log[0]->level);
        }
    }

    public function test_the_rate_limit_is_per_tenant_and_anonymous_requests_do_not_count(): void
    {
        config(['projects.requests_per_minute' => '3']);
        for ($i = 0; $i < 5; $i++) {
            $this->assertProblem($this->send('GET', '/projects/x'), 401);
        }
        for ($i = 0; $i < 3; $i++) {
            $this->assertProblem($this->send('GET', '/projects/x', null, [], $i === 1 ? self::TOKEN_A2 : self::TOKEN_A), 404);
        }
        $limited = $this->send('GET', '/projects/x', null, [], self::TOKEN_A2);
        $this->assertProblem($limited, 429);
        $this->assertMatchesRegularExpression('/^\d+$/D', (string) $limited->headers->get('Retry-After'));
        $this->assertProblem($this->send('GET', '/projects/x', null, [], self::TOKEN_B), 404);
    }

    public function test_the_access_log_uses_the_route_and_the_request_id(): void
    {
        $id = $this->createProject(self::TOKEN_A);
        $this->send('GET', "/projects/$id?token=SECRET", null, ['X-Request-Id' => 'log-1'], self::TOKEN_A);
        $line = $this->logsContaining('request GET /projects/{id} 200');
        $this->assertCount(1, $line);
        $this->assertSame('log-1', $line[0]->extra['requestId']);
        $this->assertSame([], array_filter($this->logs->getRecords(), fn (LogRecord $r) => str_contains($r->message, 'SECRET') || str_contains($r->message, $id)));
    }

    public function test_readiness_follows_the_database_but_liveness_does_not(): void
    {
        config(['database.connections.broken' => ['driver' => 'sqlite', 'database' => '/nonexistent/dir/db.sqlite'], 'database.default' => 'broken']);
        try {
            $this->assertProblem($this->send('GET', '/readyz'), 503);
            $this->send('GET', '/livez')->assertOk();
        } finally {
            config(['database.default' => 'sqlite']);
        }
        $this->assertCount(1, $this->logsContaining('readiness check failed'));
    }
}
