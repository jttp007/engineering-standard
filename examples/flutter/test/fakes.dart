import 'dart:async';

import 'package:flutter_demo/src/api.dart';
import 'package:flutter_demo/src/validation.dart';

final project = Project(
  id: '3f0c1a5e-8f8a-4c1e-9b7d-2a6f4e5d1c00',
  name: 'Apollo',
  budgetMinor: 125050,
  createdAt: DateTime.utc(2026, 12, 9, 10),
);

/// A fake API whose answers the test controls with completers.
final class FakeApi implements ProjectsApi {
  final listCalls = <Completer<List<Project>>>[];
  final createCalls = <(ProjectInput, Completer<Project>)>[];

  @override
  Future<List<Project>> listProjects() {
    final answer = Completer<List<Project>>();
    listCalls.add(answer);
    return answer.future;
  }

  @override
  Future<Project> createProject(ProjectInput input) {
    final answer = Completer<Project>();
    createCalls.add((input, answer));
    return answer.future;
  }
}
