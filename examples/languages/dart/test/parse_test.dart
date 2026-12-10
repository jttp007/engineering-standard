import 'dart:convert';
import 'dart:io';

import 'package:lang_demo/parse.dart';
import 'package:test/test.dart';

void main() {
  final vectors = jsonDecode(
    File('../vectors/create-user.json').readAsStringSync(),
  ) as List<Object?>;

  test('reads all shared vectors', () {
    expect(vectors, hasLength(28));
  });

  group('shared vectors', () {
    for (final vector in vectors.cast<Map<String, Object?>>()) {
      test(vector['name'] as String, () {
        final result = parseCreateUser(vector['input']);
        if (vector['ok'] == true) {
          final expected = vector['value'] as Map<String, Object?>;
          // A switch over a sealed type: leaving out a case is a compile error.
          switch (result) {
            case Parsed(:final value):
              expect(value.email, expected['email']);
              expect(value.role.name, expected['role']);
              expect(value.displayName, expected['displayName']);
            case Invalid(:final errors):
              fail('expected a value, got $errors');
          }
        } else {
          final expected = [
            for (final error
                in (vector['errors'] as List<Object?>)
                    .cast<Map<String, Object?>>())
              FieldError(error['field'] as String, error['code'] as String),
          ];
          expect(result, isA<Invalid>());
          expect((result as Invalid).errors, expected);
        }
      });
    }
  });

  group('Dart specifics', () {
    test('a map that did not come from jsonDecode is not an object', () {
      // Map<Object, Object?> is not Map<String, Object?>, even with string keys.
      final result = parseCreateUser(<Object, Object?>{'email': 'a@b.co'});
      expect((result as Invalid).errors, [
        const FieldError(r'$', 'not_object'),
      ]);
    });

    test('length counts runes, not UTF-16 code units', () {
      const emoji = '\u{1F600}';
      expect(emoji.length, 2);
      expect(emoji.runes.length, 1);
    });

    test('String.trim removes U+00A0 and U+FEFF', () {
      expect(' x﻿'.trim(), 'x');
    });
  });
}
