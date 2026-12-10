import 'dart:async';

import 'package:material_ui/material_ui.dart';

import 'api.dart';
import 'new_project_page.dart';
import 'projects_page.dart';

class ProjectsApp extends StatefulWidget {
  const ProjectsApp({super.key, required this.api});

  final ProjectsApi api;

  @override
  State<ProjectsApp> createState() => _ProjectsAppState();
}

class _ProjectsAppState extends State<ProjectsApp> {
  final _navigator = GlobalKey<NavigatorState>();
  final _list = GlobalKey<ProjectsPageState>();

  void _openNewProject() {
    final navigator = _navigator.currentState;
    if (navigator == null) return;
    unawaited(
      navigator.push(
        MaterialPageRoute<void>(
          builder: (_) => NewProjectPage(
            api: widget.api,
            onCreated: (_) {
              navigator.pop();
              unawaited(_list.currentState?.reload());
            },
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      navigatorKey: _navigator,
      title: 'Projects',
      theme: ThemeData(colorSchemeSeed: const Color(0xFF0B57D0)),
      home: ProjectsPage(
        key: _list,
        api: widget.api,
        onNewProject: _openNewProject,
        onOpenProject: (_) {},
      ),
    );
  }
}
