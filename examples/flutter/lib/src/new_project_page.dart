import 'dart:async';

import 'package:material_ui/material_ui.dart';

import 'api.dart';
import 'validation.dart';

const _labels = {
  Field.name: 'Project name',
  Field.budget: 'Budget in US dollars',
};

class NewProjectPage extends StatefulWidget {
  const NewProjectPage({super.key, required this.api, required this.onCreated});

  final ProjectsApi api;
  final ValueChanged<Project> onCreated;

  @override
  State<NewProjectPage> createState() => _NewProjectPageState();
}

class _NewProjectPageState extends State<NewProjectPage> {
  final _name = TextEditingController();
  final _budget = TextEditingController();
  final _summaryFocus = FocusNode(debugLabel: 'error summary');
  FieldErrors _errors = const {};
  String? _status;
  bool _pending = false;

  @override
  void dispose() {
    _name.dispose();
    _budget.dispose();
    _summaryFocus.dispose();
    super.dispose();
  }

  void _showErrors(FieldErrors errors) {
    setState(() => _errors = errors);
    // After the summary is built, move focus (and the screen reader) to it.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _summaryFocus.requestFocus();
    });
  }

  Future<void> _submit() async {
    // The button is disabled while pending, but a second tap can arrive in the
    // same frame, before the rebuild; this check stops it.
    if (_pending) return;
    setState(() => _status = null);
    switch (parseProject(name: _name.text, budget: _budget.text)) {
      case Rejected(:final errors):
        _showErrors(errors);
      case Valid(:final input):
        setState(() {
          _errors = const {};
          _pending = true;
        });
        try {
          final project = await widget.api.createProject(input);
          // The user may have left while the request was in flight.
          if (!mounted) return;
          widget.onCreated(project);
        } on ApiException catch (error) {
          if (!mounted) return;
          if (error.fieldErrors.isNotEmpty) {
            _showErrors(error.fieldErrors);
          } else {
            setState(() => _status = error.message);
          }
        } finally {
          if (mounted) setState(() => _pending = false);
        }
    }
  }

  @override
  Widget build(BuildContext context) {
    final problems = [
      for (final field in Field.values)
        if (_errors[field] case final message?) '${_labels[field]}: $message',
    ];
    return Scaffold(
      appBar: AppBar(title: const Text('New project')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (problems.isNotEmpty)
            Focus(
              focusNode: _summaryFocus,
              child: Semantics(
                container: true,
                liveRegion: true,
                child: DecoratedBox(
                  decoration: BoxDecoration(
                    border: Border.all(
                      color: Theme.of(context).colorScheme.error,
                      width: 2,
                    ),
                  ),
                  child: Padding(
                    padding: const EdgeInsets.all(12),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          problems.length == 1
                              ? 'There is a problem'
                              : 'There are ${problems.length} problems',
                        ),
                        for (final problem in problems) Text(problem),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          const SizedBox(height: 12),
          TextField(
            controller: _name,
            enabled: !_pending,
            textInputAction: TextInputAction.next,
            autocorrect: false,
            decoration: InputDecoration(
              labelText: _labels[Field.name],
              errorText: _errors[Field.name],
            ),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _budget,
            enabled: !_pending,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            textInputAction: TextInputAction.done,
            onSubmitted: (_) => unawaited(_submit()),
            decoration: InputDecoration(
              labelText: _labels[Field.budget],
              errorText: _errors[Field.budget],
            ),
          ),
          if (_status case final status?)
            Padding(
              padding: const EdgeInsets.only(top: 12),
              child: Semantics(liveRegion: true, child: Text(status)),
            ),
          const SizedBox(height: 12),
          FilledButton(
            onPressed: _pending ? null : () => unawaited(_submit()),
            child: Text(_pending ? 'Creating…' : 'Create project'),
          ),
        ],
      ),
    );
  }
}
