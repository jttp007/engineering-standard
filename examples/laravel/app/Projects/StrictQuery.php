<?php

namespace App\Projects;

/**
 * Reads the raw query string. PHP's own parsing keeps the last of repeated
 * names (?currency=EUR&currency=GBP gives "GBP") and turns "currency[]=EUR"
 * into an array, so neither can be checked after the fact.
 */
final class StrictQuery
{
    public const CURRENCIES = ['EUR', 'GBP', 'JPY'];

    /** @return array<string, list<string>> */
    public static function parse(?string $raw): array
    {
        $pairs = [];
        foreach (explode('&', $raw ?? '') as $part) {
            if ($part === '') {
                continue;
            }
            [$name, $value] = array_pad(explode('=', $part, 2), 2, '');
            $pairs[rawurldecode(str_replace('+', ' ', $name))][] = rawurldecode(str_replace('+', ' ', $value));
        }

        return $pairs;
    }

    /** @return array{0: string|null, 1: list<array{pointer: string, detail: string}>} */
    public static function currency(?string $raw): array
    {
        $pairs = self::parse($raw);
        $errors = [];
        $values = $pairs['currency'] ?? [];
        if (count($values) !== 1) {
            $errors[] = ['pointer' => '/currency', 'detail' => 'must be given once'];
        } elseif (! in_array($values[0], self::CURRENCIES, true)) {
            $errors[] = ['pointer' => '/currency', 'detail' => 'must be one of '.implode(', ', self::CURRENCIES)];
        }
        $extra = array_values(array_filter(array_map(strval(...), array_keys($pairs)), fn (string $n) => $n !== 'currency'));
        sort($extra, SORT_STRING);
        foreach ($extra as $name) {
            $errors[] = ['pointer' => Problems::pointer($name), 'detail' => 'is not allowed'];
        }

        return $errors === [] ? [$values[0], []] : [null, $errors];
    }
}
