<?php

namespace Tests\Unit;

use App\Projects\Problems;
use Illuminate\Http\Exceptions\HttpResponseException;
use Illuminate\Http\JsonResponse;
use Illuminate\Support\Facades\Context;
use PHPUnit\Framework\Attributes\DataProvider;
use RuntimeException;
use Symfony\Component\HttpKernel\Exception\HttpException;
use Tests\TestCase;

final class ProblemsTest extends TestCase
{
    public static function pointers(): array
    {
        return [['name', '/name'], ['a/b', '/a~1b'], ['a~b', '/a~0b'], ['~1', '/~01'], ['', '/']];
    }

    #[DataProvider('pointers')]
    public function test_pointers_escape_tilde_before_slash(string $name, string $pointer): void
    {
        $this->assertSame($pointer, Problems::pointer($name));
    }

    public function test_field_errors_are_capped_at_20(): void
    {
        $errors = array_map(fn (int $i) => ['pointer' => "/f$i", 'detail' => 'is not allowed'], range(1, 50));
        $this->assertCount(20, Problems::response(422, $errors)->getData(true)['errors']);
    }

    public function test_a_problem_carries_the_request_id_and_no_detail(): void
    {
        Context::add('requestId', 'r-1');
        $response = Problems::fromThrowable(new RuntimeException('Password=hunter2'));
        $this->assertSame(['type' => 'about:blank', 'title' => 'Internal Server Error', 'status' => 500, 'requestId' => 'r-1'], $response->getData(true));
        $this->assertSame('application/problem+json', $response->headers->get('Content-Type'));
    }

    public function test_a_finished_response_passes_through(): void
    {
        $response = new JsonResponse(['ok' => true], 409);
        $this->assertSame($response, Problems::fromThrowable(new HttpResponseException($response)));
    }

    public function test_only_listed_headers_pass_through(): void
    {
        $response = Problems::fromThrowable(new HttpException(405, 'secret', null, ['Allow' => 'GET, HEAD', 'X-Debug' => 'secret']));
        $this->assertSame('GET, HEAD', $response->headers->get('Allow'));
        $this->assertNull($response->headers->get('X-Debug'));
        $this->assertStringNotContainsString('secret', (string) $response->getContent());
    }
}
