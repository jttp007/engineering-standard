<?php

namespace App\Projects;

use JsonException;
use stdClass;

/**
 * Decodes a request body the way the standard requires. json_decode alone
 * keeps the last of duplicate names, and Laravel's $request->json() turns
 * malformed JSON into an empty array without an error.
 */
final class StrictJson
{
    public const MAX_DEPTH = 32;

    /** @throws InvalidJson for malformed JSON, nesting deeper than MAX_DEPTH, or duplicate names */
    public static function decode(string $body): mixed
    {
        try {
            // Depth counts the outermost value too; BIGINT_AS_STRING keeps
            // integers too large for PHP from becoming floats silently.
            $value = json_decode($body, false, self::MAX_DEPTH + 1, JSON_THROW_ON_ERROR | JSON_BIGINT_AS_STRING);
        } catch (JsonException) {
            throw new InvalidJson('malformed JSON');
        }
        self::rejectDuplicateNames($body);

        return $value;
    }

    /** Scans the (already valid) text and compares each object's decoded member names. */
    private static function rejectDuplicateNames(string $json): void
    {
        $stack = [];
        $length = strlen($json);
        for ($i = 0; $i < $length; $i++) {
            $c = $json[$i];
            if ($c === '"') {
                $start = $i;
                for ($i++; $json[$i] !== '"'; $i++) {
                    if ($json[$i] === '\\') {
                        $i++;
                    }
                }
                $top = array_key_last($stack);
                if ($top !== null && $stack[$top]['object'] && $stack[$top]['expectName']) {
                    $name = json_decode(substr($json, $start, $i - $start + 1), true, 1, JSON_THROW_ON_ERROR);
                    if (isset($stack[$top]['names'][$name])) {
                        throw new InvalidJson('duplicate member name');
                    }
                    $stack[$top]['names'][$name] = true;
                    $stack[$top]['expectName'] = false;
                }
            } elseif ($c === '{') {
                $stack[] = ['object' => true, 'names' => [], 'expectName' => true];
            } elseif ($c === '[') {
                $stack[] = ['object' => false];
            } elseif ($c === '}' || $c === ']') {
                array_pop($stack);
            } elseif ($c === ',') {
                $top = array_key_last($stack);
                if ($stack[$top]['object']) {
                    $stack[$top]['expectName'] = true;
                }
            }
        }
    }

    /** @return array<string, mixed>|null the members of a JSON object, or null for any other value */
    public static function members(mixed $value): ?array
    {
        return $value instanceof stdClass ? get_object_vars($value) : null;
    }
}
