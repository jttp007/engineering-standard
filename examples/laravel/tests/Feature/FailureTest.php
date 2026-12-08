<?php

namespace Tests\Feature;

use Illuminate\Database\QueryException;
use Illuminate\Support\Facades\Schema;
use Monolog\Level;
use Monolog\LogRecord;
use PHPUnit\Framework\Attributes\DataProvider;
use Tests\TestCase;

/** An unexpected exception inside a controller. */
final class FailureTest extends TestCase
{
    public static function debug(): array
    {
        return [[false], [true]];
    }

    #[DataProvider('debug')]
    public function test_an_unhandled_exception_is_a_bare_500_and_the_detail_goes_only_to_the_log(bool $debug): void
    {
        config(['app.debug' => $debug]);
        $id = $this->createProject(self::TOKEN_A);
        Schema::drop('projects');

        $response = $this->send('GET', "/projects/$id", null, ['X-Request-Id' => 'failure-1', 'Accept' => 'text/html'], self::TOKEN_A);
        $problem = $this->assertProblem($response, 500);
        $this->assertSame('failure-1', $problem['requestId']);
        $this->assertSame('failure-1', $response->headers->get('X-Request-Id'));
        $this->assertSame("default-src 'none'; frame-ancestors 'none'", $response->headers->get('Content-Security-Policy'));
        foreach (['projects', 'select', 'SQLSTATE', 'Exception', 'trace'] as $word) {
            $this->assertStringNotContainsStringIgnoringCase($word, (string) $response->getContent());
        }

        $errors = array_values(array_filter($this->logs->getRecords(), fn (LogRecord $r) => $r->level === Level::Error));
        $this->assertCount(1, $errors);
        $this->assertInstanceOf(QueryException::class, $errors[0]->context['exception']);
        $this->assertSame('failure-1', $errors[0]->extra['requestId']);
        $access = $this->logsContaining('request GET /projects/{id} 500');
        $this->assertCount(1, $access);
        $this->assertSame('failure-1', $access[0]->extra['requestId']);
    }
}
