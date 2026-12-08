<?php

namespace Tests\Feature;

use App\Models\Project;
use App\Projects\StrictJson;
use Illuminate\Database\Eloquent\MassAssignmentException;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Foundation\Exceptions\Handler;
use Illuminate\Http\Request;
use Illuminate\Routing\Middleware\SubstituteBindings;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Route;
use Illuminate\Support\Facades\Validator;
use RuntimeException;
use Tests\Support\Upstream;
use Tests\TestCase;

/**
 * What Laravel and PHP do when nobody chooses otherwise. Each test shows a
 * default the guide warns about, and that the example does not inherit it.
 */
final class DefaultsTest extends TestCase
{
    private static function jsonRequest(string $body): Request
    {
        return Request::create('/x', 'POST', server: ['CONTENT_TYPE' => 'application/json'], content: $body);
    }

    public function test_request_json_hides_malformed_bodies_and_keeps_the_last_duplicate(): void
    {
        $this->assertSame([], self::jsonRequest('{"name":')->json()->all());
        $this->assertSame([], self::jsonRequest('not json')->all());
        $this->assertSame(['name' => 'y'], self::jsonRequest('{"name":"x","name":"y"}')->json()->all());
        $this->assertSame(['x'], self::jsonRequest('"x"')->json()->all());

        $this->expectException(\App\Projects\InvalidJson::class);
        StrictJson::decode('{"name":"x","name":"y"}');
    }

    public function test_the_integer_rule_accepts_strings_and_booleans(): void
    {
        foreach (['5', ' 5', true, 5] as $value) {
            $this->assertTrue(Validator::make(['n' => $value], ['n' => 'integer'])->passes(), var_export($value, true));
        }
        foreach (['5', ' 5', true, 5.0] as $value) {
            $this->assertTrue(Validator::make(['n' => $value], ['n' => 'integer:strict'])->fails(), var_export($value, true));
        }
        $this->assertTrue(Validator::make(['n' => 5], ['n' => 'integer:strict'])->passes());
    }

    public function test_validated_drops_unknown_fields_silently_and_all_keeps_them(): void
    {
        $request = self::jsonRequest('{"name":"x","tenant_id":"tenant-b"}');
        $validated = Validator::make($request->all(), ['name' => 'required|string'])->validated();
        $this->assertSame(['name' => 'x'], $validated);
        $this->assertSame('tenant-b', $request->all()['tenant_id']);
    }

    public function test_strict_models_refuse_unfillable_attributes_instead_of_dropping_them(): void
    {
        try {
            (new Project)->fill(['name' => 'x', 'tenant_id' => 'tenant-b']);
            $this->fail('the attribute was dropped silently');
        } catch (MassAssignmentException) {
            // the application turned strict mode on at boot
        }
        $strict = Model::preventsSilentlyDiscardingAttributes();
        try {
            Model::preventSilentlyDiscardingAttributes(false);
            $this->assertNull((new Project)->fill(['name' => 'x', 'tenant_id' => 'tenant-b'])->tenant_id);
        } finally {
            Model::preventSilentlyDiscardingAttributes($strict);
        }
    }

    public function test_php_keeps_the_last_repeated_query_parameter(): void
    {
        $this->assertSame('GBP', Request::create('/x?currency=EUR&currency=GBP')->query('currency'));
        $this->assertSame(['EUR'], Request::create('/x?currency[]=EUR')->query('currency'));
        $this->assertSame("EUR\n", Request::create('/x?currency=EUR%0A')->query('currency'));
        $this->assertSame(1, preg_match('/^[A-Z]{3}$/', "EUR\n"));
        $this->assertSame(0, preg_match('/^[A-Z]{3}$/D', "EUR\n"));
    }

    public function test_the_http_client_waits_30_seconds_follows_redirects_and_accepts_500(): void
    {
        $options = Http::getOptions();
        $this->assertSame(30, $options['timeout']);
        $this->assertSame(10, $options['connect_timeout']);
        $this->assertSame('9', (string) json_decode(Http::get(Upstream::url('redirect').'rates/EUR')->body())->rate);
        $failed = Http::get(Upstream::url('status-500').'rates/EUR');
        $this->assertSame(500, $failed->status());
        $this->assertTrue($failed->failed());
    }

    public function test_implicit_route_model_binding_ignores_the_tenant(): void
    {
        $id = $this->createProject(self::TOKEN_A);
        Route::get('/bound/{project}', fn (Project $project) => $project->view())->middleware(SubstituteBindings::class);
        $this->get("/bound/$id")->assertOk()->assertJson(['id' => $id]);
        $this->assertProblem($this->send('GET', "/projects/$id", null, [], self::TOKEN_B), 404);
    }

    public function test_debug_mode_puts_the_exception_in_the_default_json_error(): void
    {
        config(['app.debug' => true]);
        $request = Request::create('/x', server: ['HTTP_ACCEPT' => 'application/json']);
        $leaked = (new Handler($this->app))->render($request, new RuntimeException('Password=hunter2'));
        $this->assertStringContainsString('hunter2', (string) $leaked->getContent());
        $this->assertStringContainsString('trace', (string) $leaked->getContent());

        $ours = $this->app->make(\Illuminate\Contracts\Debug\ExceptionHandler::class)->render($request, new RuntimeException('Password=hunter2'));
        $this->assertStringNotContainsString('hunter2', (string) $ours->getContent());
        $this->assertSame(500, $ours->getStatusCode());
    }

    public function test_the_framework_serves_the_local_disk_unless_told_not_to(): void
    {
        $defaults = require base_path('vendor/laravel/framework/config/filesystems.php');
        $this->assertTrue($defaults['disks']['local']['serve']);
        $this->assertFalse(config('filesystems.disks.local.serve'));
        $this->assertProblem($this->send('GET', '/storage/x'), 404);
    }
}
