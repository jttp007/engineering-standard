<?php

namespace Tests\Unit;

use App\Projects\CreateProjectInput;
use App\Projects\StrictJson;
use PHPUnit\Framework\Attributes\DataProvider;
use Tests\TestCase;

final class CreateProjectInputTest extends TestCase
{
    /** @return list<string> */
    private static function errors(string $json): array
    {
        [$input, $errors] = CreateProjectInput::validate(StrictJson::decode($json));
        self::assertNull($input);

        return array_map(fn ($e) => trim($e['pointer'].' '.$e['detail']), $errors);
    }

    public function test_a_valid_body_is_trimmed(): void
    {
        $this->assertSame([['name' => 'Roof', 'budgetCents' => 0], []], CreateProjectInput::validate(StrictJson::decode('{"name":"  Roof  ","budgetCents":0}')));
    }

    public function test_boundaries_are_inclusive(): void
    {
        $this->assertNotNull(CreateProjectInput::validate(StrictJson::decode('{"name":"'.str_repeat('x', 100).'","budgetCents":1000000000}'))[0]);
        $this->assertNotNull(CreateProjectInput::validate(StrictJson::decode('{"name":"'.str_repeat('é', 100).'","budgetCents":1}'))[0]);
        $this->assertSame(['/name must be 1 to 100 characters'], self::errors('{"name":"'.str_repeat('x', 101).'","budgetCents":1}'));
        $this->assertSame(['/budgetCents must be between 0 and 1000000000'], self::errors('{"name":"x","budgetCents":1000000001}'));
        $this->assertSame(['/budgetCents must be between 0 and 1000000000'], self::errors('{"name":"x","budgetCents":-1}'));
    }

    public function test_missing_and_blank_fields_are_required(): void
    {
        $this->assertSame(['/budgetCents is required', '/name is required'], self::errors('{}'));
        $this->assertSame(['/name is required'], self::errors('{"name":"   ","budgetCents":1}'));
        $this->assertSame(['/budgetCents is required', '/name is required'], self::errors('{"name":null,"budgetCents":null}'));
    }

    public static function schema(): array
    {
        return [
            ['{"name":"x","budgetCents":"5"}', ['/budgetCents has the wrong type']],
            ['{"name":"x","budgetCents":1.5}', ['/budgetCents has the wrong type']],
            ['{"name":"x","budgetCents":1.0}', ['/budgetCents has the wrong type']],
            ['{"name":"x","budgetCents":1e3}', ['/budgetCents has the wrong type']],
            ['{"name":"x","budgetCents":true}', ['/budgetCents has the wrong type']],
            ['{"name":"x","budgetCents":99999999999999999999}', ['/budgetCents has the wrong type']],
            ['{"name":5,"budgetCents":1}', ['/name has the wrong type']],
            ['{"name":["x"],"budgetCents":1}', ['/name has the wrong type']],
            ['{"Name":"x","budgetCents":1}', ['/Name is not allowed']],
            ['{"name":"x","budgetCents":1,"id":"y","a/b":1,"0":1}', ['/0 is not allowed', '/a~1b is not allowed', '/id is not allowed']],
            ['[]', ['must be a JSON object']],
            ['"x"', ['must be a JSON object']],
            ['null', ['must be a JSON object']],
        ];
    }

    #[DataProvider('schema')]
    public function test_schema_violations_point_at_the_field(string $json, array $expected): void
    {
        $this->assertSame($expected, self::errors($json));
    }
}
