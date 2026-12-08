<?php

namespace Tests\Unit;

use App\Projects\InvalidJson;
use App\Projects\StrictJson;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;

final class StrictJsonTest extends TestCase
{
    public function test_valid_json_decodes_to_objects(): void
    {
        $value = StrictJson::decode('{"a":{"b":[1,{"c":"d"}]},"e":"f"}');
        $this->assertSame(['a', 'e'], array_keys(StrictJson::members($value)));
        $this->assertNull(StrictJson::members(StrictJson::decode('[]')));
        $this->assertNull(StrictJson::members(StrictJson::decode('"x"')));
        $this->assertSame([], StrictJson::members(StrictJson::decode('{}')));
    }

    public static function malformed(): array
    {
        return [
            'empty' => [''],
            'whitespace' => ['   '],
            'unclosed' => ['{'],
            'trailing data' => ['{"a":1} {}'],
            'trailing comma' => ['{"a":1,}'],
            'comment' => ['{"a":/*c*/1}'],
            'single quotes' => ["{'a':1}"],
            'duplicate' => ['{"a":1,"a":2}'],
            'duplicate after escape' => ['{"a":1,"\u0061":2}'],
            'nested duplicate' => ['{"x":[{"k":1,"k":1}]}'],
            'too deep' => ['{"x":'.str_repeat('[', 40).str_repeat(']', 40).'}'],
            'invalid UTF-8' => ["{\"a\":\"\xC3\x28\"}"],
        ];
    }

    #[DataProvider('malformed')]
    public function test_malformed_json_is_refused(string $body): void
    {
        $this->expectException(InvalidJson::class);
        StrictJson::decode($body);
    }

    public function test_same_names_in_different_objects_are_allowed(): void
    {
        $value = StrictJson::decode('{"a":{"a":1},"b":[{"a":1},{"a":2}],"c":"\"a\",\"a\""}');
        $this->assertSame(['a', 'b', 'c'], array_keys(StrictJson::members($value)));
    }

    public function test_nesting_up_to_the_limit_is_allowed(): void
    {
        $this->assertNotNull(StrictJson::decode(str_repeat('[', 32).str_repeat(']', 32)));
        $this->expectException(InvalidJson::class);
        StrictJson::decode(str_repeat('[', 33).str_repeat(']', 33));
    }

    public function test_large_integers_stay_exact(): void
    {
        $this->assertSame('123456789012345678901234567890', StrictJson::members(StrictJson::decode('{"n":123456789012345678901234567890}'))['n']);
    }
}
