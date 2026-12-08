<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

/**
 * @property string $token_sha256
 * @property string $tenant_id
 * @property string $user_id
 */
final class ApiToken extends Model
{
    protected $fillable = ['token_sha256', 'tenant_id', 'user_id'];
}
