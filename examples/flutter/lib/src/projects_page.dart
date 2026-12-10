import 'dart:async';

import 'package:material_ui/material_ui.dart';

import 'api.dart';
import 'validation.dart';

sealed class _View {
  const _View();
}

final class _Loading extends _View {
  const _Loading();
}

final class _Failed extends _View {
  const _Failed(this.message);

  final String message;
}

final class _Loaded extends _View {
  const _Loaded(this.projects);

  final List<Project> projects;
}

/// Every data view has four states: loading, error with a way to retry,
/// empty, and the data.
class ProjectsPage extends StatefulWidget {
  const ProjectsPage({
    super.key,
    required this.api,
    required this.onNewProject,
    required this.onOpenProject,
  });

  final ProjectsApi api;
  final VoidCallback onNewProject;
  final ValueChanged<String> onOpenProject;

  @override
  State<ProjectsPage> createState() => ProjectsPageState();
}

class ProjectsPageState extends State<ProjectsPage> {
  _View _view = const _Loading();

  // Futures cannot be cancelled, so each load gets a number and only the
  // latest one may change the screen; an older answer that arrives late, or
  // any answer after the page is gone, is dropped.
  int _generation = 0;

  @override
  void initState() {
    super.initState();
    unawaited(_load());
  }

  /// Loads the list again; the app calls it after a project is created.
  Future<void> reload() {
    setState(() => _view = const _Loading());
    return _load();
  }

  Future<void> _load() async {
    final generation = ++_generation;
    _View next;
    try {
      next = _Loaded(await widget.api.listProjects());
    } on ApiException catch (error) {
      next = _Failed(error.message);
    } on Exception {
      next = const _Failed('Something went wrong.');
    }
    if (!mounted || generation != _generation) return;
    setState(() => _view = next);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Projects')),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: widget.onNewProject,
        icon: const Icon(Icons.add),
        label: const Text('New project'),
      ),
      body: switch (_view) {
        _Loading() => const Center(
          child: CircularProgressIndicator(semanticsLabel: 'Loading projects'),
        ),
        _Failed(:final message) => Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // A live region, so TalkBack and VoiceOver read the error.
              Semantics(liveRegion: true, child: Text(message)),
              const SizedBox(height: 12),
              FilledButton(
                onPressed: () => unawaited(reload()),
                child: const Text('Try again'),
              ),
            ],
          ),
        ),
        _Loaded(:final projects) when projects.isEmpty => const Padding(
          padding: EdgeInsets.all(16),
          child: Text('No projects yet.'),
        ),
        _Loaded(:final projects) => ListView.builder(
          itemCount: projects.length,
          itemBuilder: (context, index) {
            final project = projects[index];
            return ListTile(
              title: Text(project.name),
              subtitle: Text('Budget ${formatMinor(project.budgetMinor)}'),
              onTap: () => widget.onOpenProject(project.id),
            );
          },
        ),
      },
    );
  }
}
