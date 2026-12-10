import 'package:http/http.dart' as http;
import 'package:material_ui/material_ui.dart';

import 'src/api.dart';
import 'src/app.dart';

/// This example has no sign-in. An app reads the token from the Keychain or
/// Keystore through a TokenStore implementation.
final class _SignedOut implements TokenStore {
  const _SignedOut();

  @override
  Future<String?> read() async => null;
}

void main() {
  // Values passed with --dart-define are compiled into the app, and anyone who
  // unpacks it can read them: use them for configuration, never for secrets.
  const apiBase = String.fromEnvironment(
    'API_BASE',
    defaultValue: 'https://api.example.com',
  );
  runApp(
    ProjectsApp(
      api: HttpProjectsApi(
        baseUrl: Uri.parse(apiBase),
        tokens: const _SignedOut(),
        client: http.Client(),
      ),
    ),
  );
}
