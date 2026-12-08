<?php

namespace Tests;

use App\Models\ApiToken;
use Illuminate\Contracts\Console\Kernel;
use Illuminate\Foundation\Application;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Foundation\Testing\TestCase as BaseTestCase;
use Illuminate\Testing\TestResponse;
use Monolog\Handler\TestHandler;
use Monolog\LogRecord;

abstract class TestCase extends BaseTestCase
{
    use RefreshDatabase;

    public const TOKEN_A = 'token-a-0123456789abcdef';

    public const TOKEN_A2 = 'token-a2-0123456789abcdef';

    public const TOKEN_B = 'token-b-0123456789abcdef';

    protected TestHandler $logs;

    public function createApplication(): Application
    {
        $app = require __DIR__.'/../bootstrap/app.php';
        $app->make(Kernel::class)->bootstrap();

        return $app;
    }

    protected function setUp(): void
    {
        parent::setUp();
        $this->logs = new TestHandler;
        config([
            'logging.default' => 'capture',
            'logging.channels.capture' => ['driver' => 'monolog', 'handler' => TestHandler::class],
        ]);
        app('log')->forgetChannel('capture');
        app('log')->channel('capture')->getLogger()->setHandlers([$this->logs]);
        foreach ([[self::TOKEN_A, 'tenant-a', 'alice'], [self::TOKEN_A2, 'tenant-a', 'anna'], [self::TOKEN_B, 'tenant-b', 'bob']] as [$token, $tenant, $user]) {
            ApiToken::query()->create(['token_sha256' => hash('sha256', $token), 'tenant_id' => $tenant, 'user_id' => $user]);
        }
    }

    /**
     * Sends a raw request through the application.
     *
     * @param  array<string, string>  $headers
     */
    protected function send(string $method, string $uri, ?string $body = null, array $headers = [], ?string $token = null): TestResponse
    {
        $server = [];
        if ($token !== null) {
            $headers['Authorization'] = 'Bearer '.$token;
        }
        if ($body !== null) {
            $headers += ['Content-Type' => 'application/json', 'Content-Length' => (string) strlen($body)];
        }
        foreach ($headers as $name => $value) {
            $key = strtoupper(str_replace('-', '_', $name));
            $server[in_array($key, ['CONTENT_TYPE', 'CONTENT_LENGTH'], true) ? $key : 'HTTP_'.$key] = $value;
        }

        return $this->call($method, $uri, [], [], [], $server, $body);
    }

    protected function createProject(string $token, string $name = 'Apollo', int $budgetCents = 100): string
    {
        $response = $this->send('POST', '/projects', json_encode(['name' => $name, 'budgetCents' => $budgetCents]), [], $token);
        $response->assertStatus(201);

        return $response->json('id');
    }

    /** Asserts a problem-details response with this status and returns its body. */
    protected function assertProblem(TestResponse $response, int $status): array
    {
        $this->assertSame($status, $response->getStatusCode(), (string) $response->getContent());
        $this->assertSame('application/problem+json', $response->headers->get('Content-Type'));
        $problem = json_decode((string) $response->getContent(), true, 8, JSON_THROW_ON_ERROR);
        $this->assertSame($status, $problem['status']);
        $this->assertSame('about:blank', $problem['type']);
        $this->assertArrayNotHasKey('detail', $problem);
        $this->assertArrayNotHasKey('message', $problem);

        return $problem;
    }

    /** @return list<LogRecord> */
    protected function logsContaining(string $text): array
    {
        return array_values(array_filter($this->logs->getRecords(), fn (LogRecord $r) => str_contains($r->message, $text)));
    }
}
