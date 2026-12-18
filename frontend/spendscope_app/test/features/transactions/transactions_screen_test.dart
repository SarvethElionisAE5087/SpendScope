import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/formatting/dates.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';
import '../../helpers/pump_app.dart';

final Map<String, dynamic> food = categoryJson(
  id: 'c-food',
  name: 'Food',
  icon: 'restaurant',
  color: '#F4511E',
);

Future<FakeBackend> openHome(
  WidgetTester tester, {
  Map<String, dynamic>? page,
  Size size = phoneSize,
  Brightness brightness = Brightness.light,
}) async {
  final session = savedSession();
  session.backend
    ..reply('GET', 'transactions', 200, page ?? pageJson([]))
    ..reply('GET', 'categories', 200, {
      'items': [food],
    });
  await pumpSpendScopeApp(
    tester,
    backend: session.backend,
    tokenStore: session.store,
    size: size,
    platformBrightness: brightness,
  );
  await openSection(tester, 'Transactions');
  return session.backend;
}

Map<String, Object?> lastListQuery(FakeBackend backend) =>
    backend.requestsTo('GET', 'transactions').last.queryParameters;

void main() {
  testWidgets('shows transactions by day with en-IN amounts and totals', (
    tester,
  ) async {
    await openHome(
      tester,
      page: pageJson(
        [
          transactionJson(
            id: 't1',
            amount: '450.00',
            occurredOn: '2026-11-29',
            category: food,
            merchant: 'Fresh Mart',
          ),
          transactionJson(
            id: 't2',
            amount: '1200.50',
            occurredOn: '2026-11-29',
            category: food,
            note: 'Dinner',
          ),
          transactionJson(
            id: 't3',
            type: 'income',
            amount: '125000.00',
            occurredOn: '2026-11-28',
            incomeSource: {'id': 's1', 'name': 'Day job'},
          ),
        ],
        income: '125000.00',
        expense: '1650.50',
      ),
    );

    expect(find.text(Dates.dayHeading(DateTime(2026, 11, 29))), findsOneWidget);
    expect(find.text(Dates.dayHeading(DateTime(2026, 11, 28))), findsOneWidget);
    expect(find.text('Fresh Mart'), findsOneWidget);
    expect(find.text('−₹450.00'), findsOneWidget);
    expect(find.text('−₹1,200.50'), findsOneWidget);
    expect(find.text('+₹1,25,000.00'), findsOneWidget); // Indian grouping
    expect(find.text('₹1,25,000.00'), findsOneWidget); // income total
    expect(find.text('₹1,650.50'), findsOneWidget); // expense total
  });

  testWidgets("a day's transactions share one card", (tester) async {
    await openHome(
      tester,
      page: pageJson([
        transactionJson(
          id: 't1',
          amount: '450.00',
          occurredOn: '2026-11-29',
          category: food,
          merchant: 'Fresh Mart',
        ),
        transactionJson(
          id: 't2',
          amount: '1200.50',
          occurredOn: '2026-11-29',
          category: food,
          note: 'Dinner',
        ),
      ]),
    );

    Finder cardOf(String text) =>
        find.ancestor(of: find.text(text), matching: find.byType(Card));
    expect(
      tester.element(cardOf('Fresh Mart')),
      tester.element(cardOf('−₹1,200.50')),
    );
  });

  group('search and filter chips', () {
    bool selected(WidgetTester tester, String label) => tester
        .widget<ChoiceChip>(find.widgetWithText(ChoiceChip, label))
        .selected;

    testWidgets('the search field is a rounded pill', (tester) async {
      await openHome(tester);

      final field = tester.widget<TextField>(
        find.widgetWithText(TextField, 'Search merchant or note'),
      );
      final border = field.decoration!.enabledBorder! as OutlineInputBorder;
      expect(border.borderRadius, const BorderRadius.all(Radius.circular(28)));
      expect(field.decoration!.prefixIcon, isNotNull);
    });

    testWidgets('the type chips show which one filters the list', (
      tester,
    ) async {
      final semantics = tester.ensureSemantics();
      final backend = await openHome(tester);
      expect(selected(tester, 'All'), isTrue);

      await tapAndSettle(tester, find.widgetWithText(ChoiceChip, 'Income'));

      expect(lastListQuery(backend)['type'], 'income');
      expect(selected(tester, 'Income'), isTrue);
      expect(selected(tester, 'All'), isFalse);
      expect(
        tester.getSemantics(find.widgetWithText(ChoiceChip, 'Income')),
        matchesSemantics(
          label: 'Income',
          isSelected: true,
          hasSelectedState: true,
          isButton: true,
          hasEnabledState: true,
          isEnabled: true,
          isFocusable: true,
          hasTapAction: true,
          hasFocusAction: true,
        ),
      );

      await tapAndSettle(tester, find.text('Clear filters'));
      expect(selected(tester, 'All'), isTrue);
      semantics.dispose();
    });

    testWidgets('a chosen category shows on its chip, filled green', (
      tester,
    ) async {
      final backend = await openHome(tester);

      await tapAndSettle(tester, find.byTooltip('Filter by category'));
      await tapAndSettle(tester, find.text('Food').last);

      expect(lastListQuery(backend)['category_id'], 'c-food');
      final chip = tester.widget<Chip>(
        find.ancestor(of: find.text('Food'), matching: find.byType(Chip)),
      );
      final scheme = Theme.of(tester.element(find.byType(Chip))).colorScheme;
      expect(chip.backgroundColor, scheme.primaryContainer);
    });
  });

  testWidgets('an empty list invites the first expense', (tester) async {
    await openHome(tester);

    expect(find.text('No transactions yet'), findsOneWidget);
    expect(find.byTooltip('Add transaction'), findsOneWidget);
  });

  testWidgets('the type filter and search are sent to the backend', (
    tester,
  ) async {
    final backend = await openHome(tester);

    await tapAndSettle(tester, find.widgetWithText(ChoiceChip, 'Expenses'));
    expect(lastListQuery(backend)['type'], 'expense');

    await tester.enterText(
      find.widgetWithText(TextField, 'Search merchant or note'),
      'fresh',
    );
    await tester.pump(const Duration(milliseconds: 500)); // debounce
    await tester.pumpAndSettle();
    expect(lastListQuery(backend)['q'], 'fresh');
    expect(lastListQuery(backend)['type'], 'expense');

    await tapAndSettle(tester, find.text('Clear filters'));
    expect(lastListQuery(backend).containsKey('q'), isFalse);
    expect(lastListQuery(backend).containsKey('type'), isFalse);
  });

  testWidgets('the next page loads at the end of the list', (tester) async {
    final session = savedSession();
    session.backend.on(
      'GET',
      'transactions',
      (request) => FakeResponse(
        200,
        request.queryParameters['cursor'] == 'page-2'
            ? pageJson([transactionJson(id: 'old', merchant: 'Older shop')])
            : pageJson([
                transactionJson(id: 'new', merchant: 'Newer shop'),
              ], nextCursor: 'page-2'),
      ),
    );
    await pumpSpendScopeApp(
      tester,
      backend: session.backend,
      tokenStore: session.store,
    );
    await openSection(tester, 'Transactions');

    expect(find.text('Newer shop'), findsOneWidget);
    expect(find.text('Older shop'), findsOneWidget);
    expect(
      session.backend
          .requestsTo('GET', 'transactions')
          .map((r) => r.queryParameters['cursor']),
      contains('page-2'),
    );
  });

  testWidgets('phones add with the + button', (tester) async {
    await openHome(tester);

    await tapAndSettle(tester, find.byTooltip('Add transaction'));

    expect(find.widgetWithText(AppBar, 'Add transaction'), findsOneWidget);
  });

  testWidgets('wide windows add with a toolbar button or Ctrl+N', (
    tester,
  ) async {
    await openHome(tester, size: desktopSize);
    expect(find.byType(NavigationRail), findsOneWidget);
    expect(find.byType(FloatingActionButton), findsNothing);

    await tester.sendKeyDownEvent(LogicalKeyboardKey.controlLeft);
    await tester.sendKeyEvent(LogicalKeyboardKey.keyN);
    await tester.sendKeyUpEvent(LogicalKeyboardKey.controlLeft);
    await tester.pumpAndSettle();
    expect(find.widgetWithText(AppBar, 'Add transaction'), findsOneWidget);

    await tapAndSettle(tester, find.byType(BackButton));
    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Add'));
    expect(find.widgetWithText(AppBar, 'Add transaction'), findsOneWidget);
  });

  testWidgets('the sections are one tap away', (tester) async {
    await openHome(tester);

    Finder tab(String label) => find.descendant(
      of: find.byType(NavigationBar),
      matching: find.text(label),
    );

    await tapAndSettle(tester, tab('Home'));
    expect(homeScreen(), findsOneWidget);

    await tapAndSettle(tester, tab('Budgets'));
    expect(find.widgetWithText(AppBar, 'Budgets'), findsOneWidget);

    await tapAndSettle(tester, tab('Goals'));
    expect(find.widgetWithText(AppBar, 'Savings goals'), findsOneWidget);

    await tapAndSettle(tester, tab('More'));
    await tapAndSettle(tester, find.widgetWithText(ListTile, 'Categories'));
    expect(find.widgetWithText(AppBar, 'Categories'), findsOneWidget);
    expect(
      tester.widget<NavigationBar>(find.byType(NavigationBar)).selectedIndex,
      4,
      reason: 'Categories belongs to More',
    );

    await tapAndSettle(tester, tab('More'));
    await tapAndSettle(tester, find.widgetWithText(ListTile, 'Income sources'));
    expect(find.widgetWithText(AppBar, 'Income sources'), findsOneWidget);

    await tapAndSettle(tester, tab('Transactions'));
    expect(transactionsScreen(), findsOneWidget);
  });

  for (final brightness in Brightness.values) {
    testWidgets('accessible in the ${brightness.name} theme', (tester) async {
      final semantics = tester.ensureSemantics();
      await openHome(
        tester,
        brightness: brightness,
        page: pageJson([
          transactionJson(id: 't1', category: food, merchant: 'Fresh Mart'),
        ], expense: '450.00'),
      );

      await expectAccessible(tester);
      semantics.dispose();
    });
  }
}
