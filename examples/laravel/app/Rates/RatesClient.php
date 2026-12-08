<?php

namespace App\Rates;

use Illuminate\Http\Client\ConnectionException;
use Illuminate\Http\Client\Factory;
use Illuminate\Http\Client\RequestException;
use InvalidArgumentException;
use JsonException;
use Throwable;

/**
 * Calls the exchange-rate service with one deadline for the whole call
 * (connect, headers and body), no redirects, a response size cap, and a
 * check of the response. Laravel's Http client by default waits 30 seconds,
 * follows up to 5 redirects, and does not treat a 500 as an error.
 */
final class RatesClient
{
    public const MAX_RESPONSE_BYTES = 16384;

    public function __construct(
        private readonly Factory $http,
        private readonly string $baseUrl,
        private readonly float $timeout,
    ) {}

    /** @return string the rate as a decimal string, such as "1.005" */
    public function rate(string $currency): string
    {
        // /D: without it, "$" also matches before a trailing newline.
        if (preg_match('/^[A-Z]{3}$/D', $currency) !== 1) {
            throw new InvalidArgumentException('invalid currency code');
        }
        try {
            $response = $this->http
                ->baseUrl(rtrim($this->baseUrl, '/').'/')
                ->timeout($this->timeout)
                ->connectTimeout(min($this->timeout, 1.0))
                ->withoutRedirecting()
                ->accept('application/json')
                ->withOptions([
                    // Do not ask for or inflate compressed bodies: a small
                    // compressed reply could expand past the cap.
                    'decode_content' => false,
                    'progress' => static function (int|float $expected, int|float $received): void {
                        if ($expected > self::MAX_RESPONSE_BYTES || $received > self::MAX_RESPONSE_BYTES) {
                            throw new ResponseTooLarge;
                        }
                    },
                ])
                ->get('rates/'.$currency);
        } catch (ConnectionException|RequestException $e) {
            throw self::translate($e);
        }
        if ($response->status() !== 200) {
            throw new UpstreamException('upstream answered '.$response->status());
        }
        $body = $response->body();
        if (strlen($body) > self::MAX_RESPONSE_BYTES) {
            throw new UpstreamException('upstream response too large');
        }

        return self::parse($body);
    }

    private static function translate(Throwable $e): UpstreamException
    {
        for ($cause = $e; $cause !== null; $cause = $cause->getPrevious()) {
            if ($cause instanceof ResponseTooLarge) {
                return new UpstreamException('upstream response too large', 0, $e);
            }
        }
        // cURL error 28: the deadline passed, whether connecting or reading.
        if (str_contains($e->getMessage(), 'cURL error 28')) {
            return new UpstreamTimeoutException('upstream did not answer in time', 0, $e);
        }

        return new UpstreamException('upstream request failed', 0, $e);
    }

    private static function parse(string $body): string
    {
        try {
            $document = json_decode($body, false, 4, JSON_THROW_ON_ERROR);
        } catch (JsonException) {
            throw new UpstreamException('upstream response did not match the contract');
        }
        $rate = is_object($document) ? ($document->rate ?? null) : null;
        if ((is_int($rate) || is_float($rate)) && $rate > 0 && $rate <= 1_000_000) {
            // The shortest text that reads back as the same float: "1.005", not 1.00499999999999989...
            return json_encode($rate, JSON_THROW_ON_ERROR | JSON_PRESERVE_ZERO_FRACTION);
        }
        throw new UpstreamException('upstream response did not match the contract');
    }
}
