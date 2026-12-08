<?php

namespace Tests\Feature;

use App\Rates\RatesClient;
use App\Rates\UpstreamException;
use App\Rates\UpstreamTimeoutException;
use Illuminate\Http\Client\Factory;
use InvalidArgumentException;
use PHPUnit\Framework\Attributes\DataProvider;
use Tests\Support\Upstream;
use Tests\TestCase;

/** The outbound client on its own, against a real local upstream. */
final class RatesClientTest extends TestCase
{
    private const DEADLINE = 0.3;

    private static function client(string $mode, float $timeout = self::DEADLINE): RatesClient
    {
        return new RatesClient(app(Factory::class), Upstream::url($mode), $timeout);
    }

    private function assertFails(string $mode, string $message, string $class = UpstreamException::class): void
    {
        try {
            self::client($mode)->rate('EUR');
            $this->fail('no exception');
        } catch (UpstreamException $e) {
            $this->assertSame($class, $e::class);
            $this->assertSame($message, $e->getMessage());
        }
    }

    public function test_asks_for_the_currency_path_as_json_without_compression(): void
    {
        Upstream::reset();
        $this->assertSame('1.25', self::client('rate-1.25')->rate('GBP'));
        $this->assertSame(['GET /rate-1.25/rates/GBP accept=application/json encoding='], Upstream::seen());
    }

    public static function badCurrencies(): array
    {
        return [['eur'], ['EURO'], ['EU'], ['../'], ['E/R'], ["EUR\n"], ['EUR?x']];
    }

    #[DataProvider('badCurrencies')]
    public function test_only_three_uppercase_letters_are_sent(string $currency): void
    {
        Upstream::reset();
        try {
            self::client('rate-1')->rate($currency);
            $this->fail('no exception');
        } catch (InvalidArgumentException) {
            $this->assertSame([], Upstream::seen());
        }
    }

    public static function statuses(): array
    {
        return [[201], [204], [304], [404], [429], [500], [503]];
    }

    #[DataProvider('statuses')]
    public function test_only_a_200_is_an_answer(int $status): void
    {
        $this->assertFails("status-$status", "upstream answered $status");
    }

    public static function offContract(): array
    {
        return [['{"rate":"1.5"}'], ['{"rate":0}'], ['{"rate":-1}'], ['{"rate":1000000.5}'], ['{"rate":null}'], ['{"Rate":1}'],
            ['[1]'], ['{"rate":1'], [''], ['<html>'], ['{"rate":{"a":{"b":{"c":1}}}}']];
    }

    #[DataProvider('offContract')]
    public function test_an_answer_outside_the_contract_is_an_error(string $body): void
    {
        $this->assertFails('raw-'.rtrim(strtr(base64_encode($body), '+/', '-_'), '='), 'upstream response did not match the contract');
    }

    public function test_rates_keep_their_decimal_text(): void
    {
        $this->assertSame('1000000', self::client('rate-1000000')->rate('EUR'));
        $this->assertSame('1.005', self::client('rate-1.005')->rate('EUR'));
        $this->assertSame('1.0e-7', self::client('rate-0.0000001')->rate('EUR'));
        $this->assertSame('2.0', self::client('rate-2.0')->rate('EUR'));
    }

    public function test_the_size_cap_is_exact(): void
    {
        $this->assertSame('2', self::client('pad-'.RatesClient::MAX_RESPONSE_BYTES)->rate('EUR'));
        $this->assertFails('pad-'.(RatesClient::MAX_RESPONSE_BYTES + 1), 'upstream response too large');
    }

    public function test_an_endless_body_stops_at_the_cap(): void
    {
        $started = microtime(true);
        $this->assertFails('endless', 'upstream response too large');
        $this->assertLessThan(self::DEADLINE, microtime(true) - $started);
    }

    public function test_a_compressed_answer_is_not_inflated(): void
    {
        $this->assertFails('gzip', 'upstream response did not match the contract');
    }

    public static function stalls(): array
    {
        return [['hang'], ['partial']];
    }

    #[DataProvider('stalls')]
    public function test_one_deadline_covers_headers_and_body(string $mode): void
    {
        $started = microtime(true);
        $this->assertFails($mode, 'upstream did not answer in time', UpstreamTimeoutException::class);
        $this->assertGreaterThan(self::DEADLINE - 0.02, microtime(true) - $started);
        $this->assertLessThan(2, microtime(true) - $started);
    }

    public function test_an_unreachable_upstream_is_an_error_not_a_timeout(): void
    {
        $socket = stream_socket_server('tcp://127.0.0.1:0');
        $port = (int) substr(strrchr(stream_socket_get_name($socket, false), ':'), 1);
        fclose($socket);
        try {
            (new RatesClient(app(Factory::class), "http://127.0.0.1:$port/", self::DEADLINE))->rate('EUR');
            $this->fail('no exception');
        } catch (UpstreamException $e) {
            $this->assertSame(UpstreamException::class, $e::class);
            $this->assertSame('upstream request failed', $e->getMessage());
        }
    }

    public function test_redirects_are_not_followed(): void
    {
        Upstream::reset();
        $this->assertFails('redirect', 'upstream answered 302');
        $this->assertSame(['GET /redirect/rates/EUR accept=application/json encoding='], Upstream::seen());
    }
}
