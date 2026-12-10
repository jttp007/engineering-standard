import 'package:flutter_demo/src/api.dart';
import 'package:flutter_demo/src/new_project_page.dart';
import 'package:flutter_demo/src/validation.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'fakes.dart';

Future<void> _open(
  WidgetTester tester,
  FakeApi api, {
  ValueChanged<Project>? onCreated,
}) => tester.pumpWidget(
  MaterialApp(
    home: NewProjectPage(api: api, onCreated: onCreated ?? (_) {}),
  ),
);

Future<void> _fill(WidgetTester tester, String name, String budget) async {
  await tester.enterText(find.widgetWithText(TextField, 'Project name'), name);
  await tester.enterText(
    find.widgetWithText(TextField, 'Budget in US dollars'),
    budget,
  );
}

final _submit = find.widgetWithText(FilledButton, 'Create project');

void main() {
  testWidgets(
    'checks the fields first, then focuses a summary of the problems',
    (tester) async {
      final api = FakeApi();
      await _open(tester, api);
      await _fill(tester, ' ', '12,50');
      await tester.tap(_submit);
      await tester.pump();
      await tester.pump();

      expect(find.text('There are 2 problems'), findsOneWidget);
      expect(find.text('Project name: Enter a project name.'), findsOneWidget);
      expect(
        find.text(
          'Budget in US dollars: Enter an amount such as 1250 or 1250.50.',
        ),
        findsOneWidget,
      );
      // Each field shows its own error too.
      expect(find.text('Enter a project name.'), findsOneWidget);
      expect(FocusManager.instance.primaryFocus?.debugLabel, 'error summary');
      expect(api.createCalls, isEmpty);
      // What the user typed is kept.
      expect(find.text('12,50'), findsOneWidget);
    },
  );

  testWidgets('sends the parsed input and hands the created project on', (
    tester,
  ) async {
    final api = FakeApi();
    Project? created;
    await _open(tester, api, onCreated: (value) => created = value);
    await _fill(tester, '  Apollo ', '1250.5');
    await tester.tap(_submit);
    await tester.pump();
    final (input, answer) = api.createCalls.single;
    expect(input, const ProjectInput(name: 'Apollo', budgetMinor: 125050));
    answer.complete(project);
    await tester.pump();
    expect(created, same(project));
  });

  testWidgets('shows server field errors in the same summary', (tester) async {
    final api = FakeApi();
    await _open(tester, api);
    await _fill(tester, 'Apollo', '10');
    await tester.tap(_submit);
    await tester.pump();
    api.createCalls.single.$2.completeError(
      const ApiException(
        ApiErrorKind.http,
        'The server answered 422.',
        status: 422,
        fieldErrors: {Field.name: 'A project with this name exists.'},
      ),
    );
    await tester.pump();
    await tester.pump();
    expect(find.text('There is a problem'), findsOneWidget);
    expect(
      find.text('Project name: A project with this name exists.'),
      findsOneWidget,
    );
    expect(FocusManager.instance.primaryFocus?.debugLabel, 'error summary');
  });

  testWidgets('shows other failures in a live region and clears old errors', (
    tester,
  ) async {
    final handle = tester.ensureSemantics();
    final api = FakeApi();
    await _open(tester, api);
    await _fill(tester, '', '10');
    await tester.tap(_submit);
    await tester.pump();
    expect(find.text('Enter a project name.'), findsOneWidget);

    await _fill(tester, 'Apollo', '10');
    await tester.tap(_submit);
    await tester.pump();
    api.createCalls.single.$2.completeError(
      const ApiException(
        ApiErrorKind.timeout,
        'The server took too long to answer.',
      ),
    );
    await tester.pump();
    expect(
      tester.getSemantics(find.text('The server took too long to answer.')),
      isSemantics(isLiveRegion: true),
    );
    expect(find.text('Enter a project name.'), findsNothing);
    handle.dispose();
  });

  testWidgets(
    'ignores a second tap in the same frame and disables the button',
    (tester) async {
      final api = FakeApi();
      await _open(tester, api);
      await _fill(tester, 'Apollo', '10');
      // Two taps without a frame in between: the button is not rebuilt yet.
      await tester.tap(_submit);
      await tester.tap(_submit);
      expect(api.createCalls, hasLength(1));
      await tester.pump();
      final button = tester.widget<FilledButton>(
        find.widgetWithText(FilledButton, 'Creating…'),
      );
      expect(button.onPressed, isNull);

      api.createCalls.single.$2.complete(project);
      await tester.pump();
      expect(tester.widget<FilledButton>(_submit).onPressed, isNotNull);
    },
  );

  testWidgets('does not report a result after the page is gone', (
    tester,
  ) async {
    final api = FakeApi();
    var created = 0;
    await _open(tester, api, onCreated: (_) => created++);
    await _fill(tester, 'Apollo', '10');
    await tester.tap(_submit);
    await tester.pump();
    await tester.pumpWidget(const SizedBox());
    api.createCalls.single.$2.complete(project);
    await tester.pump();
    expect(created, 0);
    expect(tester.takeException(), isNull);
  });

  testWidgets('meets the tap target, label and contrast guidelines', (
    tester,
  ) async {
    final handle = tester.ensureSemantics();
    await _open(tester, FakeApi());
    await _fill(tester, '', '');
    await tester.tap(_submit);
    await tester.pump();
    await expectLater(tester, meetsGuideline(androidTapTargetGuideline));
    await expectLater(tester, meetsGuideline(labeledTapTargetGuideline));
    await expectLater(tester, meetsGuideline(textContrastGuideline));
    handle.dispose();
  });
}
