<?php

namespace Tests\Unit;

use App\Projects\StrictQuery;
use PHPUnit\Framework\TestCase;

final class StrictQueryTest extends TestCase
{
    public function test_repeated_names_are_kept_in_order(): void
    {
        $this->assertSame(['a' => ['1', '2'], 'b c' => ['x/y'], 'd[]' => ['']], StrictQuery::parse('a=1&a=2&b+c=x%2Fy&d%5B%5D'));
        $this->assertSame([], StrictQuery::parse(null));
        $this->assertSame([], StrictQuery::parse(''));
    }

    public function test_exactly_one_known_currency(): void
    {
        $this->assertSame(['EUR', []], StrictQuery::currency('currency=EUR'));
        $errors = fn (?string $q) => implode('; ', array_map(fn ($e) => $e['pointer'].' '.$e['detail'], StrictQuery::currency($q)[1]));
        $this->assertSame('/currency must be given once', $errors(null));
        $this->assertSame('/currency must be given once', $errors('currency=EUR&currency=GBP'));
        $this->assertSame('/currency must be given once; /currency[] is not allowed', $errors('currency[]=EUR'));
        $this->assertSame('/currency must be one of EUR, GBP, JPY', $errors('currency=eur'));
        $this->assertSame('/currency must be one of EUR, GBP, JPY', $errors('currency=EUR%0A'));
        $this->assertSame('/a~1b is not allowed; /debug is not allowed', $errors('currency=EUR&debug=1&a%2Fb=1'));
    }
}
