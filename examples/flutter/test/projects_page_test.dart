import 'dart:async';

import 'package:flutter_demo/src/api.dart';
import 'package:flutter_demo/src/projects_page.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'fakes.dart';

Widget _app(
  FakeApi api, {
  GlobalKey<ProjectsPageState>? key,
  VoidCallback? onNewProject,
  ValueChanged<String>? onOpenProject,
  double textScale = 1,
}) => MaterialApp(
  builder: (context, child) => MediaQuery(
    data: MediaQuery.of(context)
        .copyWith(textScaler: TextScaler.linear(textScale)),
    child: child!,
  ),
  home: ProjectsPage(
    key: key,
    api: api,
    onNewProject: onNewProject ?? () {},
    onOpenProject: onOpenProject ?? (_) {},
  ),
);

void main() {
  testWidgets('shows a labelled loading indicator, then the projects', (
    tester,
  ) async {
    final handle = tester.ensureSemantics();
    final api = FakeApi();
    await tester.pumpWidget(_app(api));
    expect(find.bySemanticsLabel('Loading projects'), findsOneWidget);

    api.listCalls.single.complete([project]);
    await tester.pump();
    expect(find.bySemanticsLabel('Loading projects'), findsNothing);
    expect(find.text('Apollo'), findsOneWidget);
    expect(find.text(r'Budget $1250.50'), findsOneWidget);
    handle.dispose();
  });

  testWidgets(
    'shows the error in a live region with a retry that loads again',
    (tester) async {
      final handle = tester.ensureSemantics();
      final api = FakeApi();
      await tester.pumpWidget(_app(api));
      api.listCalls.single.completeError(
        const ApiException(
          ApiErrorKind.network,
          'We could not reach the server.',
        ),
      );
      await tester.pump();
      expect(
        tester.getSemantics(find.text('We could not reach the server.')),
        isSemantics(isLiveRegion: true),
      );

      await tester.tap(find.widgetWithText(FilledButton, 'Try again'));
      await tester.pump();
      expect(api.listCalls, hasLength(2));
      expect(find.bySemanticsLabel('Loading projects'), findsOneWidget);
      api.listCalls.last.complete([project]);
      await tester.pump();
      expect(find.text('Apollo'), findsOneWidget);
      expect(find.text('We could not reach the server.'), findsNothing);
      handle.dispose();
    },
  );

  testWidgets('shows a generic message for errors that are not API errors', (
    tester,
  ) async {
    final api = FakeApi();
    await tester.pumpWidget(_app(api));
    api.listCalls.single.completeError(Exception('stack trace detail'));
    await tester.pump();
    expect(find.text('Something went wrong.'), findsOneWidget);
    expect(find.textContaining('stack trace'), findsNothing);
  });

  testWidgets('says so when there are no projects', (tester) async {
    final api = FakeApi();
    await tester.pumpWidget(_app(api));
    api.listCalls.single.complete([]);
    await tester.pump();
    expect(find.text('No projects yet.'), findsOneWidget);
  });

  testWidgets('ignores the late answer of an earlier load', (tester) async {
    final api = FakeApi();
    final key = GlobalKey<ProjectsPageState>();
    await tester.pumpWidget(_app(api, key: key));
    final first = api.listCalls.single;
    unawaited(key.currentState!.reload());
    api.listCalls.last.complete([project]);
    await tester.pump();
    first.complete([]);
    await tester.pump();
    expect(find.text('Apollo'), findsOneWidget);
    expect(find.text('No projects yet.'), findsNothing);
  });

  testWidgets('drops an answer that arrives after the page is gone', (
    tester,
  ) async {
    final api = FakeApi();
    await tester.pumpWidget(_app(api));
    await tester.pumpWidget(const SizedBox());
    // setState after dispose would throw here.
    api.listCalls.single.complete([project]);
    await tester.pump();
    expect(tester.takeException(), isNull);
  });

  testWidgets('opens a project and the new-project form', (tester) async {
    final api = FakeApi();
    String? opened;
    var newProject = 0;
    await tester.pumpWidget(
      _app(
        api,
        onOpenProject: (id) => opened = id,
        onNewProject: () => newProject++,
      ),
    );
    api.listCalls.single.complete([project]);
    await tester.pump();
    await tester.tap(find.text('Apollo'));
    expect(opened, project.id);
    await tester.tap(find.text('New project'));
    expect(newProject, 1);
  });

  testWidgets('meets the tap target, label and contrast guidelines', (
    tester,
  ) async {
    final handle = tester.ensureSemantics();
    final api = FakeApi();
    await tester.pumpWidget(_app(api));
    api.listCalls.single.complete([project]);
    await tester.pump();
    await expectLater(tester, meetsGuideline(androidTapTargetGuideline));
    await expectLater(tester, meetsGuideline(iOSTapTargetGuideline));
    await expectLater(tester, meetsGuideline(labeledTapTargetGuideline));
    await expectLater(tester, meetsGuideline(textContrastGuideline));
    handle.dispose();
  });

  testWidgets('lays out without overflow at twice the text size', (
    tester,
  ) async {
    final api = FakeApi();
    await tester.pumpWidget(_app(api, textScale: 2));
    api.listCalls.single.completeError(
      const ApiException(
        ApiErrorKind.network,
        'We could not reach the server. Check your connection and try again.',
      ),
    );
    await tester.pump();
    expect(tester.takeException(), isNull);
    await tester.tap(find.widgetWithText(FilledButton, 'Try again'));
    api.listCalls.last.complete([project]);
    await tester.pump();
    expect(tester.takeException(), isNull);
  });
}
