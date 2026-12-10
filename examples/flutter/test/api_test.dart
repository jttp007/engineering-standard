import 'dart:async';
import 'dart:convert';

import 'package:flutter_demo/src/api.dart';
import 'package:flutter_demo/src/validation.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

final class _Tokens implements TokenStore {
  const _Tokens(this.token);

  final String? token;

  @override
  Future<String?> read() async => token;
}

const _projectJson = {
  'id': '3f0c1a5e-8f8a-4c1e-9b7d-2a6f4e5d1c00',
  'name': 'Apollo',
  'budgetMinor': 125050,
  'createdAt': '2026-12-09T10:00:00Z',
};

HttpProjectsApi _api(
  MockClientHandler handler, {
  String? token = 'token-123',
  Duration timeout = const Duration(seconds: 10),
}) => HttpProjectsApi(
  baseUrl: Uri.parse('https://api.example.com'),
  tokens: _Tokens(token),
  client: MockClient(handler),
  timeout: timeout,
);

http.Response _json(Object body, [int status = 200]) => http.Response(
  jsonEncode(body),
  status,
  headers: {'content-type': 'application/json'},
);

Future<ApiException> _failure(Future<Object?> call) async {
  try {
    await call;
  } on ApiException catch (error) {
    return error;
  }
  fail('expected an ApiException');
}

void main() {
  test('refuses a base URL that is not https', () {
    expect(
      () => HttpProjectsApi(
        baseUrl: Uri.parse('http://api.example.com'),
        tokens: const _Tokens(null),
        client: MockClient((_) async => http.Response('', 200)),
      ),
      throwsArgumentError,
    );
  });

  test(
    'sends the token as a Bearer header, and none without a token',
    () async {
      final seen = <http.Request>[];
      Future<http.Response> handler(http.Request request) async {
        seen.add(request);
        return _json({
          'projects': [_projectJson],
        });
      }

      final projects = await _api(handler).listProjects();
      expect(projects.single.name, 'Apollo');
      expect(seen.single.url, Uri.parse('https://api.example.com/projects'));
      expect(seen.single.headers['Authorization'], 'Bearer token-123');

      await _api(handler, token: null).listProjects();
      expect(seen.last.headers.containsKey('Authorization'), isFalse);
    },
  );

  test(
    'treats an answer of the wrong shape as an error, not as data',
    () async {
      final wrongType = await _failure(
        _api(
          (_) async => _json({
            'projects': [
              {..._projectJson, 'budgetMinor': '1250'},
            ],
          }),
        ).listProjects(),
      );
      expect(wrongType.kind, ApiErrorKind.invalidResponse);

      final badId = await _failure(
        _api(
          (_) async => _json({
            'projects': [
              {..._projectJson, 'id': '../admin'},
            ],
          }),
        ).listProjects(),
      );
      expect(badId.kind, ApiErrorKind.invalidResponse);

      final notJson = await _failure(
        _api((_) async => http.Response('<html>', 200)).listProjects(),
      );
      expect(notJson.kind, ApiErrorKind.invalidResponse);
    },
  );

  test(
    'turns 401 into a sign-in-again error and others into http errors',
    () async {
      final unauthorized = await _failure(
        _api((_) async => _json({}, 401)).listProjects(),
      );
      expect(unauthorized.kind, ApiErrorKind.unauthorized);

      final server = await _failure(
        _api((_) async => _json({}, 503)).listProjects(),
      );
      expect(server.kind, ApiErrorKind.http);
      expect(server.status, 503);
      expect(server.message, 'The server answered 503.');
    },
  );

  test('sends the budget as decimal text and maps 422 field errors', () async {
    late http.Request sent;
    final error = await _failure(
      _api((request) async {
        sent = request;
        return _json({
          'errors': {'name': 'Taken.', 'budget': 'Too high.', 'role': 'x'},
        }, 422);
      }).createProject(const ProjectInput(name: 'Apollo', budgetMinor: 125050)),
    );
    expect(error.fieldErrors, {
      Field.name: 'Taken.',
      Field.budget: 'Too high.',
    });
    expect(sent.method, 'POST');
    expect(jsonDecode(sent.body), {'name': 'Apollo', 'budget': '1250.50'});
    expect(sent.headers['Content-Type'], startsWith('application/json'));
  });

  test('returns the created project', () async {
    final created = await _api((_) async => _json(_projectJson, 201))
        .createProject(const ProjectInput(name: 'Apollo', budgetMinor: 125050));
    expect(created.id, _projectJson['id']);
    expect(created.createdAt, DateTime.utc(2026, 12, 9, 10));
  });

  test('tells a network failure from a deadline', () async {
    final offline = await _failure(
      _api((_) async => throw http.ClientException('Connection refused'))
          .listProjects(),
    );
    expect(offline.kind, ApiErrorKind.network);

    final hanging = Completer<http.Response>();
    final slow = await _failure(
      _api(
        (_) => hanging.future,
        timeout: const Duration(milliseconds: 50),
      ).listProjects(),
    );
    expect(slow.kind, ApiErrorKind.timeout);
  });
}
