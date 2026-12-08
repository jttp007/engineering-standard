<?php

namespace App\Http\Middleware;

use App\Models\ApiToken;
use App\Projects\Identity;
use App\Projects\Problems;
use Closure;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;

/**
 * Reads "Authorization: Bearer token68" and looks the token up by its
 * SHA-256 digest, so no stored secret is compared.
 */
final class AuthenticateToken
{
    public function handle(Request $request, Closure $next): Response
    {
        $values = $request->headers->all('authorization');
        if (count($values) !== 1 || ! is_string($values[0])
            || preg_match('/^Bearer ([A-Za-z0-9._~+\/-]{20,512}=*)$/D', $values[0], $match) !== 1) {
            return Problems::unauthorized();
        }
        $token = ApiToken::query()->where('token_sha256', hash('sha256', $match[1]))->first();
        if ($token === null) {
            return Problems::unauthorized();
        }
        $request->attributes->set('identity', new Identity($token->tenant_id, $token->user_id));

        return $next($request);
    }
}
