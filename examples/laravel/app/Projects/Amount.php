<?php

namespace App\Projects;

use Brick\Math\BigDecimal;
use Brick\Math\RoundingMode;

final class Amount
{
    /**
     * Converts in decimal and rounds half up. In binary floating point
     * 100 x 1.005 is 100.49999999999999, and whether round() gets such
     * values right depends on how it pre-rounds, which has changed between
     * PHP releases.
     */
    public static function minor(int $cents, string $rate): int
    {
        return BigDecimal::of($cents)->multipliedBy(BigDecimal::of($rate))->toScale(0, RoundingMode::HalfUp)->toInt();
    }
}
