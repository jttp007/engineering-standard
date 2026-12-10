/// The same input rules as the web and React Native examples, so a form on
/// the phone and the server agree. The server still checks every request:
/// this copy is for fast feedback.
library;

const nameMax = 80;
const budgetMaxMinor = 100000000; // 1,000,000.00

final _budgetFormat = RegExp(r'^\d{1,7}(\.\d{1,2})?$');

enum Field { name, budget }

typedef FieldErrors = Map<Field, String>;

final class ProjectInput {
  const ProjectInput({required this.name, required this.budgetMinor});

  final String name;

  /// Money in integer cents: no floating point.
  final int budgetMinor;

  @override
  bool operator ==(Object other) =>
      other is ProjectInput &&
      other.name == name &&
      other.budgetMinor == budgetMinor;

  @override
  int get hashCode => Object.hash(name, budgetMinor);

  @override
  String toString() => 'ProjectInput($name, $budgetMinor)';
}

sealed class ParseResult {
  const ParseResult();
}

final class Valid extends ParseResult {
  const Valid(this.input);

  final ProjectInput input;
}

final class Rejected extends ParseResult {
  const Rejected(this.errors);

  final FieldErrors errors;
}

/// Decimal text to minor units without floating point: "12.5" becomes 1250.
int toMinorUnits(String text) {
  final parts = text.split('.');
  final fraction = parts.length > 1 ? parts[1].padRight(2, '0') : '00';
  return int.parse(parts[0]) * 100 + int.parse(fraction);
}

/// Minor units as dollars and cents, such as $1250.50.
String formatMinor(int minor) {
  final cents = (minor % 100).toString().padLeft(2, '0');
  return '\$${minor ~/ 100}.$cents';
}

ParseResult parseProject({required String name, required String budget}) {
  final errors = <Field, String>{};
  final trimmedName = name.trim();
  if (trimmedName.isEmpty) {
    errors[Field.name] = 'Enter a project name.';
  } else if (trimmedName.runes.length > nameMax) {
    errors[Field.name] = 'Use $nameMax characters or fewer.';
  }
  final trimmedBudget = budget.trim();
  var budgetMinor = 0;
  if (trimmedBudget.isEmpty) {
    errors[Field.budget] = 'Enter a budget.';
  } else if (!_budgetFormat.hasMatch(trimmedBudget)) {
    errors[Field.budget] = 'Enter an amount such as 1250 or 1250.50.';
  } else {
    budgetMinor = toMinorUnits(trimmedBudget);
    if (budgetMinor <= 0 || budgetMinor > budgetMaxMinor) {
      errors[Field.budget] = 'Enter an amount from 0.01 to 1,000,000.00.';
    }
  }
  if (errors.isNotEmpty) return Rejected(errors);
  return Valid(ProjectInput(name: trimmedName, budgetMinor: budgetMinor));
}
