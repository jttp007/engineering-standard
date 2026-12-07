<?php

declare(strict_types=1);

namespace LangDemo;

/**
 * Validates untrusted input decoded with json_decode($json, false), so JSON objects arrive as stdClass
 * and JSON arrays as PHP arrays. (With associative decoding, {} and [] both become arrays and cannot be told apart.)
 */
final class CreateUserParser
{
    private const KNOWN = ['email', 'role', 'displayName'];

    /**
     * @return CreateUser|list<FieldError> a value, or all errors in a fixed order
     */
    public static function parse(mixed $input): CreateUser|array
    {
        if (!$input instanceof \stdClass) {
            return [new FieldError('$', 'not_object')];
        }
        /** @var array<string, mixed> $data */
        $data = get_object_vars($input);
        $errors = [];

        $email = self::parseEmail($data, $errors);

        $role = 'member';
        if (array_key_exists('role', $data)) {
            if (is_string($data['role']) && ($data['role'] === 'member' || $data['role'] === 'viewer')) {
                $role = $data['role'];
            } else {
                $errors[] = new FieldError('role', 'invalid_role');
            }
        }

        $displayName = self::parseDisplayName($data, $errors);

        $unknown = array_map('strval', array_diff(array_keys($data), self::KNOWN));
        sort($unknown, SORT_STRING);
        foreach ($unknown as $key) {
            $errors[] = new FieldError($key, 'unknown_field');
        }

        if ($errors !== [] || $email === null) {
            return $errors;
        }

        return new CreateUser($email, $role, $displayName);
    }

    /**
     * @param array<string, mixed> $data
     * @param list<FieldError> $errors
     */
    private static function parseEmail(array $data, array &$errors): ?string
    {
        if (!array_key_exists('email', $data)) {
            $errors[] = new FieldError('email', 'required');

            return null;
        }
        $raw = $data['email'];
        if (!is_string($raw) || !mb_check_encoding($raw, 'UTF-8')) {
            $errors[] = new FieldError('email', 'invalid_email');

            return null;
        }
        $email = self::trim($raw);
        $length = mb_strlen($email, 'UTF-8');
        $at = strpos($email, '@');
        $valid = $length >= 3 && $length <= 254
            && $at !== false && $at > 0 && $at === strrpos($email, '@') && $at < strlen($email) - 1
            && preg_match('/[\s\p{Cc}]/u', $email) === 0
            && str_contains(substr($email, $at + 1), '.') && !str_ends_with($email, '.');
        if (!$valid) {
            $errors[] = new FieldError('email', 'invalid_email');

            return null;
        }

        return $email;
    }

    /**
     * @param array<string, mixed> $data
     * @param list<FieldError> $errors
     */
    private static function parseDisplayName(array $data, array &$errors): ?string
    {
        if (!array_key_exists('displayName', $data)) {
            return null;
        }
        $raw = $data['displayName'];
        if (!is_string($raw)) {
            $errors[] = new FieldError('displayName', 'invalid_type');

            return null;
        }
        $name = self::trim($raw);
        if ($name === '') {
            $errors[] = new FieldError('displayName', 'required');
        } elseif (preg_match('/\p{Cc}/u', $name) === 1) {
            $errors[] = new FieldError('displayName', 'invalid_characters');
        } elseif (mb_strlen($name, 'UTF-8') > 80) { // strlen() would count bytes
            $errors[] = new FieldError('displayName', 'too_long');
        } else {
            return $name;
        }

        return null;
    }

    /** Unicode-aware trim: PHP's trim() only strips ASCII whitespace. */
    private static function trim(string $value): string
    {
        return preg_replace('/^[\s]+|[\s]+$/u', '', $value) ?? '';
    }
}
