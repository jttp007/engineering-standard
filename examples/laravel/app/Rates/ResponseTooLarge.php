<?php

namespace App\Rates;

use RuntimeException;

/** Thrown from the transfer's progress callback to stop reading. */
final class ResponseTooLarge extends RuntimeException {}
