import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import 'validation.dart';

final class Project {
  const Project({
    required this.id,
    required this.name,
    required this.budgetMinor,
    required this.createdAt,
  });

  final String id;
  final String name;
  final int budgetMinor;
  final DateTime createdAt;

  static final _uuid = RegExp(
    r'^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
    caseSensitive: false,
  );

  /// Checks the shape of one project from the server with a pattern. Returns
  /// null when a field is missing or has the wrong type, instead of failing
  /// later with a TypeError from a cast somewhere in the UI.
  static Project? fromJson(Object? json) {
    if (json
        case {
          'id': final String id,
          'name': final String name,
          'budgetMinor': final int budgetMinor,
          'createdAt': final String createdAt,
        }
        when _uuid.hasMatch(id)) {
      final created = DateTime.tryParse(createdAt);
      if (created == null) return null;
      return Project(
        id: id,
        name: name,
        budgetMinor: budgetMinor,
        createdAt: created,
      );
    }
    return null;
  }
}

enum ApiErrorKind { network, timeout, http, unauthorized, invalidResponse }

final class ApiException implements Exception {
  const ApiException(
    this.kind,
    this.message, {
    this.status,
    this.fieldErrors = const {},
  });

  final ApiErrorKind kind;

  /// Safe to show to the user; never the raw server body.
  final String message;
  final int? status;
  final FieldErrors fieldErrors;

  @override
  String toString() => 'ApiException($kind, $status)';
}

/// Where the access token lives. In an app this is backed by the Keychain or
/// Keystore (for example through flutter_secure_storage), never by
/// SharedPreferences, which is not encrypted.
abstract interface class TokenStore {
  Future<String?> read();
}

abstract interface class ProjectsApi {
  Future<List<Project>> listProjects();
  Future<Project> createProject(ProjectInput input);
}

const _networkMessage =
    'We could not reach the server. Check your connection and try again.';
const _invalidMessage = 'The server sent an answer we could not read.';

/// The only class that talks to the server. Every call has a deadline, and
/// every response is checked before the app uses it, because installed apps
/// keep running old versions while the server changes.
final class HttpProjectsApi implements ProjectsApi {
  HttpProjectsApi({
    required this.baseUrl,
    required this.tokens,
    required this.client,
    this.timeout = const Duration(seconds: 10),
  }) {
    if (baseUrl.scheme != 'https') {
      throw ArgumentError.value(baseUrl, 'baseUrl', 'must use https');
    }
  }

  final Uri baseUrl;
  final TokenStore tokens;
  final http.Client client;
  final Duration timeout;

  Uri _uri(String path) => baseUrl.replace(path: '${baseUrl.path}$path');

  Future<http.Response> _send(
    Future<http.Response> Function(Map<String, String> headers) send, {
    Map<String, String> extraHeaders = const {},
  }) async {
    final token = await tokens.read();
    final headers = {
      'Accept': 'application/json',
      ...extraHeaders,
      if (token != null) 'Authorization': 'Bearer $token',
    };
    final http.Response response;
    try {
      // A Dart Future cannot be cancelled: after the deadline the request may
      // still finish in the background, and its answer is ignored.
      response = await send(headers).timeout(timeout);
    } on TimeoutException {
      throw const ApiException(
        ApiErrorKind.timeout,
        'The server took too long to answer.',
      );
    } on http.ClientException {
      throw const ApiException(ApiErrorKind.network, _networkMessage);
    }
    if (response.statusCode == 401) {
      throw const ApiException(
        ApiErrorKind.unauthorized,
        'Your session has ended. Sign in again.',
        status: 401,
      );
    }
    return response;
  }

  Object? _json(http.Response response) {
    try {
      return jsonDecode(utf8.decode(response.bodyBytes));
    } on FormatException {
      throw ApiException(
        ApiErrorKind.invalidResponse,
        _invalidMessage,
        status: response.statusCode,
      );
    }
  }

  ApiException _failure(http.Response response) {
    final fieldErrors = <Field, String>{};
    try {
      if (jsonDecode(utf8.decode(response.bodyBytes)) case {
        'errors': final Map<String, Object?> errors,
      }) {
        if (errors['name'] case final String name) {
          fieldErrors[Field.name] = name;
        }
        if (errors['budget'] case final String budget) {
          fieldErrors[Field.budget] = budget;
        }
      }
    } on FormatException {
      // Not problem details; keep the generic message.
    }
    return ApiException(
      ApiErrorKind.http,
      'The server answered ${response.statusCode}.',
      status: response.statusCode,
      fieldErrors: fieldErrors,
    );
  }

  ApiException _invalid(http.Response response) => ApiException(
    ApiErrorKind.invalidResponse,
    _invalidMessage,
    status: response.statusCode,
  );

  @override
  Future<List<Project>> listProjects() async {
    final response = await _send(
      (headers) => client.get(_uri('/projects'), headers: headers),
    );
    if (response.statusCode != 200) throw _failure(response);
    if (_json(response) case {'projects': final List<Object?> items}) {
      final projects = <Project>[];
      for (final item in items) {
        final project = Project.fromJson(item);
        if (project == null) throw _invalid(response);
        projects.add(project);
      }
      return projects;
    }
    throw _invalid(response);
  }

  @override
  Future<Project> createProject(ProjectInput input) async {
    final response = await _send(
      (headers) => client.post(
        _uri('/projects'),
        headers: headers,
        body: jsonEncode({
          'name': input.name,
          // Decimal text, as the server expects; formatMinor adds a dollar sign.
          'budget': formatMinor(input.budgetMinor).substring(1),
        }),
      ),
      extraHeaders: {'Content-Type': 'application/json'},
    );
    if (response.statusCode != 201) throw _failure(response);
    return Project.fromJson(_json(response)) ?? (throw _invalid(response));
  }
}
