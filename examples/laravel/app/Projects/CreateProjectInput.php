<?php

namespace App\Projects;

use Illuminate\Support\Facades\Validator;

/**
 * The create body: exactly "name" and "budgetCents", with JSON types
 * checked strictly. Laravel's plain "integer" rule accepts "5" and true.
 */
final class CreateProjectInput
{
    private const ALLOWED = ['name', 'budgetCents'];

    /**
     * @return array{0: array{name: string, budgetCents: int}|null, 1: list<array{pointer: string, detail: string}>}
     */
    public static function validate(mixed $decoded): array
    {
        $members = StrictJson::members($decoded);
        if ($members === null) {
            return [null, [['pointer' => '', 'detail' => 'must be a JSON object']]];
        }
        $unknown = array_values(array_diff(array_map(strval(...), array_keys($members)), self::ALLOWED));
        if ($unknown !== []) {
            sort($unknown, SORT_STRING);

            return [null, array_map(fn (string $n) => ['pointer' => Problems::pointer($n), 'detail' => 'is not allowed'], $unknown)];
        }
        if (is_string($members['name'] ?? null)) {
            $members['name'] = trim($members['name']);
        }
        $validator = Validator::make($members, [
            'name' => ['bail', 'required', 'string', 'max:100'],
            'budgetCents' => ['bail', 'required', 'integer:strict', 'between:0,1000000000'],
        ], [
            'required' => 'is required',
            'string' => 'has the wrong type',
            'integer' => 'has the wrong type',
            'name.max' => 'must be 1 to 100 characters',
            'budgetCents.between' => 'must be between 0 and 1000000000',
        ]);
        if ($validator->fails()) {
            $errors = [];
            foreach ($validator->errors()->messages() as $field => $messages) {
                $errors[] = ['pointer' => Problems::pointer($field), 'detail' => $messages[0]];
            }
            usort($errors, fn (array $a, array $b) => strcmp($a['pointer'], $b['pointer']));

            return [null, $errors];
        }

        return [['name' => $members['name'], 'budgetCents' => $members['budgetCents']], []];
    }
}
