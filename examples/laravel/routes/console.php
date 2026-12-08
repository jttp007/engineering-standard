<?php

use App\Models\ApiToken;
use Illuminate\Support\Facades\Artisan;

// Prints a new token once and stores only its SHA-256 digest.
Artisan::command('projects:token {tenant} {user}', function (string $tenant, string $user): int {
    if (preg_match('/^[a-z0-9-]{1,40}$/D', $tenant) !== 1 || preg_match('/^[a-z0-9-]{1,40}$/D', $user) !== 1) {
        $this->error('tenant and user must be 1 to 40 characters of a-z, 0-9 and -');

        return 1;
    }
    $token = rtrim(strtr(base64_encode(random_bytes(32)), '+/', '-_'), '=');
    ApiToken::query()->create(['token_sha256' => hash('sha256', $token), 'tenant_id' => $tenant, 'user_id' => $user]);
    $this->line($token);

    return 0;
})->purpose('Create an API token for a tenant user');
