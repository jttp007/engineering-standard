<?php

declare(strict_types=1);

namespace LangDemo;

final readonly class FieldError
{
    public function __construct(public string $field, public string $code)
    {
    }
}
