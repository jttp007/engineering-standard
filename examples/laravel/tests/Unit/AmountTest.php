<?php

namespace Tests\Unit;

use App\Projects\Amount;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;

final class AmountTest extends TestCase
{
    public static function cases(): array
    {
        return [
            [101, '1.5', 152],
            [5, '0.5', 3],
            [7, '0.5', 4],
            [100, '1.005', 101],
            [0, '2.0', 0],
            [3, '1.0e-7', 0],
            [1_000_000_000, '1000000', 1_000_000_000_000_000],
            [977_787_402, '709.9989205', 694_227_999_898],
        ];
    }

    #[DataProvider('cases')]
    public function test_conversion_rounds_half_up_in_decimal(int $cents, string $rate, int $expected): void
    {
        $this->assertSame($expected, Amount::minor($cents, $rate));
    }

    public function test_floats_would_get_this_wrong(): void
    {
        $this->assertSame(100.49999999999999, 100 * 1.005);
        $this->assertSame(100, (int) floor(100 * 1.005 + 0.5));
    }
}
