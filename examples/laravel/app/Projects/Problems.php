<?php

namespace App\Projects;

use Illuminate\Auth\AuthenticationException;
use Illuminate\Http\Exceptions\HttpResponseException;
use Illuminate\Http\JsonResponse;
use Illuminate\Support\Facades\Context;
use Illuminate\Validation\ValidationException;
use Symfony\Component\HttpFoundation\Response;
use Symfony\Component\HttpKernel\Exception\HttpExceptionInterface;
use Throwable;

/** RFC 9457 problem details with fixed titles and no echoed input. */
final class Problems
{
    public const MAX_FIELD_ERRORS = 20;

    /** Headers a framework exception may pass on to the client. */
    private const PASSED_HEADERS = ['Allow', 'Retry-After', 'X-RateLimit-Limit', 'X-RateLimit-Remaining', 'X-RateLimit-Reset'];

    /** JSON Pointer for one member name (RFC 6901): "~" before "/". */
    public static function pointer(string $name): string
    {
        return '/'.str_replace(['~', '/'], ['~0', '~1'], $name);
    }

    /**
     * @param  list<array{pointer: string, detail: string}>|null  $errors
     * @param  array<string, string>  $headers
     */
    public static function response(int $status, ?array $errors = null, array $headers = []): JsonResponse
    {
        $body = [
            'type' => 'about:blank',
            'title' => Response::$statusTexts[$status] ?? 'Error',
            'status' => $status,
            'requestId' => Context::get('requestId'),
        ];
        if ($errors !== null) {
            $body['errors'] = array_slice($errors, 0, self::MAX_FIELD_ERRORS);
        }

        return new JsonResponse($body, $status, ['Content-Type' => 'application/problem+json', ...$headers],
            JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE);
    }

    public static function unauthorized(): JsonResponse
    {
        return self::response(401, null, ['WWW-Authenticate' => 'Bearer realm="api"']);
    }

    /** Every exception the framework would render, as a problem. */
    public static function fromThrowable(Throwable $e): Response
    {
        // Carries a finished response (the rate limiter's 429 is one); a
        // render-everything callback that ignored it would turn it into a 500.
        if ($e instanceof HttpResponseException) {
            return $e->getResponse();
        }
        if ($e instanceof HttpExceptionInterface) {
            $headers = array_intersect_key($e->getHeaders(), array_flip(self::PASSED_HEADERS));

            return self::response($e->getStatusCode(), null, array_map(strval(...), $headers));
        }
        if ($e instanceof AuthenticationException) {
            return self::unauthorized();
        }
        if ($e instanceof ValidationException) {
            $errors = [];
            foreach ($e->errors() as $field => $messages) {
                $errors[] = ['pointer' => self::pointer((string) $field), 'detail' => 'is invalid'];
            }

            return self::response(422, $errors);
        }

        return self::response(500);
    }
}
