import 'package:flutter_demo/src/validation.dart';
import 'package:flutter_test/flutter_test.dart';

FieldErrors errorsOf({required String name, required String budget}) =>
    switch (parseProject(name: name, budget: budget)) {
      Rejected(:final errors) => errors,
      Valid() => fail('expected errors'),
    };

void main() {
  test('trims the name and converts the budget to cents without floats', () {
    final result = parseProject(name: '  Apollo ', budget: ' 1250.5 ');
    expect(
      (result as Valid).input,
      const ProjectInput(name: 'Apollo', budgetMinor: 125050),
    );
    expect(toMinorUnits('0.29'), 29);
  });

  test('reports each field once, in the words the form shows', () {
    expect(errorsOf(name: ' ', budget: ''), {
      Field.name: 'Enter a project name.',
      Field.budget: 'Enter a budget.',
    });
    expect(errorsOf(name: 'x' * (nameMax + 1), budget: '1'), {
      Field.name: 'Use $nameMax characters or fewer.',
    });
  });

  test('counts the name in code points, not UTF-16 code units', () {
    final emoji = '\u{1F600}' * nameMax;
    expect(emoji.length, nameMax * 2);
    expect(parseProject(name: emoji, budget: '1'), isA<Valid>());
  });

  for (final budget in [
    '1e3',
    '-5',
    '1.234',
    '12,50',
    '12.',
    '.5',
    'Infinity',
    '12345678',
  ]) {
    test('refuses the budget "$budget"', () {
      expect(errorsOf(name: 'A', budget: budget), {
        Field.budget: 'Enter an amount such as 1250 or 1250.50.',
      });
    });
  }

  test('keeps the budget inside its range', () {
    expect(errorsOf(name: 'A', budget: '0.00'), {
      Field.budget: 'Enter an amount from 0.01 to 1,000,000.00.',
    });
    expect(
      (parseProject(name: 'A', budget: '1000000.00') as Valid).input,
      const ProjectInput(name: 'A', budgetMinor: budgetMaxMinor),
    );
  });

  test('formats cents for display', () {
    expect(formatMinor(125050), r'$1250.50');
    expect(formatMinor(7), r'$0.07');
  });
}
