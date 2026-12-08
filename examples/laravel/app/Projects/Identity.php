<?php

namespace App\Projects;

/** Who is calling: every lookup is scoped by tenant. */
final readonly class Identity
{
    public function __construct(public string $tenantId, public string $userId) {}
}
