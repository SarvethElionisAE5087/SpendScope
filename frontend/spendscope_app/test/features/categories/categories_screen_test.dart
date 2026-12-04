import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';
import '../../helpers/pump_app.dart';

final List<Map<String, dynamic>> categories = [
  categoryJson(id: 'c-food', name: 'Food', icon: 'restaurant'),
  categoryJson(id: 'c-snacks', name: 'Snacks', parentId: 'c-food'),
  categoryJson(id: 'c-old', name: 'Old hobby', archived: true),
  categoryJson(id: 'c-salary', name: 'Salary', kind: 'income'),
];

Future<FakeBackend> openCategories(
  WidgetTester tester, {
  Brightness brightness = Brightness.light,
}) async {
  final session = savedSession();
  session.backend
    ..reply('GET', 'categories', 200, {'items': categories})
    ..on(
      'POST',
      'categories',
      (request) => FakeResponse(201, categoryJson(id: 'c-new', name: 'Pets')),
    )
    ..on(
      'PATCH',
      'categories/c-food',
      (request) => FakeResponse(200, categories.first),
    );
  await pumpSpendScopeApp(
    tester,
    backend: session.backend,
    tokenStore: session.store,
    platformBrightness: brightness,
  );
  await tapAndSettle(
    tester,
    find.descendant(
      of: find.byType(NavigationBar),
      matching: find.text('Categories'),
    ),
  );
  return session.backend;
}

Future<void> openActions(WidgetTester tester, String name) =>
    tapAndSettle(tester, find.byTooltip('Actions for $name'));

void main() {
  testWidgets('lists categories by kind with sub-categories under parents', (
    tester,
  ) async {
    await openCategories(tester);

    expect(find.text('Food'), findsOneWidget);
    expect(find.text('Snacks'), findsOneWidget);
    expect(
      tester.getTopLeft(find.text('Snacks')).dx,
      greaterThan(tester.getTopLeft(find.text('Food')).dx), // indented
    );
    expect(find.text('Old hobby'), findsNothing); // archived: hidden
    expect(find.text('Salary'), findsNothing); // income

    await tapAndSettle(tester, find.text('Show archived'));
    expect(find.text('Old hobby'), findsOneWidget);

    await tapAndSettle(
      tester,
      find.descendant(
        of: find.byType(SegmentedButton<String>),
        matching: find.text('Income'),
      ),
    );
    expect(find.text('Salary'), findsOneWidget);
    expect(find.text('Food'), findsNothing);
  });

  testWidgets('adds a sub-category with a colour and icon', (tester) async {
    final backend = await openCategories(tester);
    final loads = backend.requestsTo('GET', 'categories').length;

    await tapAndSettle(tester, find.byTooltip('Add category'));
    await enterField(tester, 'Name', ' Pets ');
    await tapAndSettle(tester, find.text('None: a main category'));
    await tapAndSettle(tester, find.text('Food').last);
    await tapAndSettle(tester, find.bySemanticsLabel('Colour #4CAF50'));
    await tapAndSettle(tester, find.byTooltip('pets'));
    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Save'));

    expect(backend.lastBody('POST', 'categories'), {
      'name': 'Pets',
      'kind': 'expense',
      'parent_id': 'c-food',
      'color': '#4CAF50',
      'icon': 'pets',
    });
    expect(find.byType(AlertDialog), findsNothing);
    expect(backend.requestsTo('GET', 'categories').length, greaterThan(loads));
  });

  testWidgets('a name is required', (tester) async {
    final backend = await openCategories(tester);

    await tapAndSettle(tester, find.byTooltip('Add category'));
    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Save'));

    expect(find.text('Enter a name.'), findsOneWidget);
    expect(backend.requestsTo('POST', 'categories'), isEmpty);
  });

  testWidgets('archive from the menu', (tester) async {
    final backend = await openCategories(tester);

    await openActions(tester, 'Food');
    await tapAndSettle(tester, find.text('Archive'));

    expect(backend.lastBody('PATCH', 'categories/c-food'), {
      'is_archived': true,
    });
    expect(find.text('Food archived'), findsOneWidget);
  });

  testWidgets('a category in use is not deleted; Archive is offered (D-24)', (
    tester,
  ) async {
    final backend = await openCategories(tester);
    backend.on(
      'DELETE',
      'categories/c-food',
      (_) => FakeResponse.problem(
        409,
        'category_in_use',
        detail:
            'This category has transactions. Archive it instead to keep them '
            'in your history.',
      ),
    );

    await openActions(tester, 'Food');
    await tapAndSettle(tester, find.text('Delete'));
    expect(find.textContaining('Archive it instead'), findsOneWidget);

    await tapAndSettle(tester, find.widgetWithText(SnackBarAction, 'Archive'));
    expect(backend.lastBody('PATCH', 'categories/c-food'), {
      'is_archived': true,
    });
  });

  for (final brightness in Brightness.values) {
    testWidgets('accessible in the ${brightness.name} theme', (tester) async {
      final semantics = tester.ensureSemantics();
      await openCategories(tester, brightness: brightness);

      await expectAccessible(tester);
      semantics.dispose();
    });
  }
}
