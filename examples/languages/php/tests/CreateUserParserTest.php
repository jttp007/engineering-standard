<?php

declare(strict_types=1);

namespace LangDemo\Tests;

use LangDemo\CreateUser;
use LangDemo\CreateUserParser;
use LangDemo\FieldError;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;

final class CreateUserParserTest extends TestCase
{
    /**
     * Each vector is read twice: as objects (so the input keeps the object/list distinction) and as
     * arrays (so expectations can be checked with precise types).
     *
     * @return iterable<string, array{mixed, CreateUser|list<FieldError>}>
     */
    public static function vectors(): iterable
    {
        $text = file_get_contents(__DIR__ . '/../../vectors/create-user.json');
        self::assertIsString($text);
        $asObjects = json_decode($text, false, 512, JSON_THROW_ON_ERROR);
        $asArrays = json_decode($text, true, 512, JSON_THROW_ON_ERROR);
        self::assertIsArray($asObjects);
        self::assertIsArray($asArrays);
        self::assertGreaterThanOrEqual(26, count($asArrays));

        foreach ($asArrays as $i => $vector) {
            self::assertIsArray($vector);
            $object = $asObjects[$i] ?? null;
            self::assertInstanceOf(\stdClass::class, $object);
            $name = self::str($vector['name'] ?? null);
            yield $name => [$object->input, self::expected($vector)];
        }
    }

    /**
     * @param array<mixed> $vector
     * @return CreateUser|list<FieldError>
     */
    private static function expected(array $vector): CreateUser|array
    {
        if (($vector['ok'] ?? null) === true) {
            $value = $vector['value'] ?? null;
            self::assertIsArray($value);
            $displayName = $value['displayName'] ?? null;

            return new CreateUser(
                self::str($value['email'] ?? null),
                self::str($value['role'] ?? null),
                $displayName === null ? null : self::str($displayName),
            );
        }
        $errors = $vector['errors'] ?? null;
        self::assertIsArray($errors);
        $out = [];
        foreach ($errors as $error) {
            self::assertIsArray($error);
            $out[] = new FieldError(self::str($error['field'] ?? null), self::str($error['code'] ?? null));
        }

        return $out;
    }

    private static function str(mixed $value): string
    {
        self::assertIsString($value);

        return $value;
    }

    /** @param CreateUser|list<FieldError> $expected */
    #[DataProvider('vectors')]
    public function testSharedVector(mixed $input, CreateUser|array $expected): void
    {
        self::assertEquals($expected, CreateUserParser::parse($input));
    }

    public function testLengthIsCountedInCharactersNotBytes(): void
    {
        $input = (object) ['email' => 'a@b.co', 'displayName' => str_repeat('é', 80)];
        self::assertInstanceOf(CreateUser::class, CreateUserParser::parse($input));
    }

    public function testAssociativeDecodingCannotTellAnObjectFromAList(): void
    {
        // This is why the parser takes json_decode(..., false): both decode to an empty array otherwise.
        self::assertSame(json_decode('{}', true), json_decode('[]', true));
        self::assertEquals([new FieldError('$', 'not_object')], CreateUserParser::parse(json_decode('[]', false)));
    }

    public function testTheStandardTrimMissesUnicodeSpace(): void
    {
        $nbsp = "\u{00A0}";
        self::assertNotSame('a@b.co', trim($nbsp . 'a@b.co' . $nbsp));
        $result = CreateUserParser::parse((object) ['email' => $nbsp . 'a@b.co' . $nbsp]);
        self::assertInstanceOf(CreateUser::class, $result);
        self::assertSame('a@b.co', $result->email);
    }
}
