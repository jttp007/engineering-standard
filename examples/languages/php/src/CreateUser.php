<?php

declare(strict_types=1);

namespace LangDemo;

final readonly class CreateUser
{
    public function __construct(public string $email, public string $role, public ?string $displayName)
    {
    }
}
