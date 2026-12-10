/// Parses an untrusted "create user" payload, following the rules in
/// ../vectors/create-user.json, which seven other languages also run.
library;

/// The role a new user may ask for. `admin` is not one of them.
enum Role { member, viewer }

final class FieldError {
  const FieldError(this.field, this.code);

  final String field;
  final String code;

  @override
  bool operator ==(Object other) =>
      other is FieldError && other.field == field && other.code == code;

  @override
  int get hashCode => Object.hash(field, code);

  @override
  String toString() => '$field: $code';
}

final class CreateUser {
  const CreateUser({
    required this.email,
    required this.role,
    required this.displayName,
  });

  final String email;
  final Role role;
  final String? displayName;
}

/// The result is a sealed type, so a `switch` over it must handle both cases.
sealed class ParseResult {
  const ParseResult();
}

final class Parsed extends ParseResult {
  const Parsed(this.value);

  final CreateUser value;
}

final class Invalid extends ParseResult {
  const Invalid(this.errors);

  final List<FieldError> errors;
}

const _known = {'email', 'role', 'displayName'};

// `\s` with `unicode: true` follows the JavaScript definition, which includes
// U+00A0 and U+FEFF; `\p{Cc}` is the Unicode control category.
final _whitespace = RegExp(r'\s', unicode: true);
final _control = RegExp(r'\p{Cc}', unicode: true);

/// Validates [input], usually the result of `jsonDecode`. Its static type is
/// `Object?` on purpose: nothing about it is trusted until it is checked.
ParseResult parseCreateUser(Object? input) {
  // `jsonDecode` gives Map<String, dynamic>; any other map is not JSON.
  if (input is! Map<String, Object?>) {
    return const Invalid([FieldError(r'$', 'not_object')]);
  }
  final errors = <FieldError>[];

  // containsKey tells a missing key from an explicit null; `input['email']`
  // returns null for both.
  final email = switch (input.containsKey('email')) {
    false => const FieldError('email', 'required'),
    true => _parseEmail(input['email']),
  };
  if (email is FieldError) errors.add(email);

  var role = Role.member;
  if (input.containsKey('role')) {
    switch (input['role']) {
      case 'member':
        role = Role.member;
      case 'viewer':
        role = Role.viewer;
      default:
        errors.add(const FieldError('role', 'invalid_role'));
    }
  }

  final displayName = input.containsKey('displayName')
      ? _parseDisplayName(input['displayName'])
      : null;
  if (displayName is FieldError) errors.add(displayName);

  // String.compareTo orders by UTF-16 code units, like the other languages.
  final unknown = input.keys.where((key) => !_known.contains(key)).toList()
    ..sort();
  errors.addAll(unknown.map((key) => FieldError(key, 'unknown_field')));

  if (errors.isNotEmpty) return Invalid(errors);
  return Parsed(
    CreateUser(
      email: email as String,
      role: role,
      displayName: displayName as String?,
    ),
  );
}

/// Returns the trimmed email or a [FieldError].
Object _parseEmail(Object? raw) {
  if (raw is! String) return const FieldError('email', 'invalid_email');
  // String.trim removes Unicode White_Space, including U+00A0.
  final email = raw.trim();
  // Length in code points (runes), not UTF-16 code units.
  final length = email.runes.length;
  final at = email.indexOf('@');
  final valid =
      length >= 3 &&
      length <= 254 &&
      at > 0 &&
      at == email.lastIndexOf('@') &&
      at < email.length - 1 &&
      !_whitespace.hasMatch(email) &&
      !_control.hasMatch(email) &&
      email.substring(at + 1).contains('.') &&
      !email.endsWith('.');
  return valid ? email : const FieldError('email', 'invalid_email');
}

/// Returns the trimmed display name or a [FieldError].
Object _parseDisplayName(Object? raw) {
  if (raw is! String) return const FieldError('displayName', 'invalid_type');
  final name = raw.trim();
  if (name.isEmpty) return const FieldError('displayName', 'required');
  if (_control.hasMatch(name)) {
    return const FieldError('displayName', 'invalid_characters');
  }
  if (name.runes.length > 80) {
    return const FieldError('displayName', 'too_long');
  }
  return name;
}
