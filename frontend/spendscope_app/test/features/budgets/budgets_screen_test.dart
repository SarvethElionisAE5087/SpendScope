import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/formatting/months.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';
import '../../helpers/pump_app.dart';

Map<String, dynamic> budgetJson({
  required String id,
  Map<String, dynamic>? category,
  String amount = '5000.00',
  String spent = '4059.00',
  String remaining = '941.00',
  String percent = '81.18',
  String status = 'ok',
}) => {
  'id': id,
  'category': category,
  'month': '2026-12',
  'amount': amount,
  'repeats_monthly': true,
  'alert_thresholds': [80, 100],
  'spent': spent,
  'remaining': remaining,
  'percent_used': percent,
  'status': status,
};

final Map<String, dynamic> groceries = categoryJson(
  id: 'c-food',
  name: 'Groceries',
);

Future<FakeBackend> openBudgets(
  WidgetTester tester, {
  bool empty = false,
  Brightness brightness = Brightness.light,
}) async {
  final session = savedSession();
  session.backend
    ..reply('GET', 'categories', 200, {
      'items': [
        groceries,
        categoryJson(id: 'c-transport', name: 'Transport'),
        categoryJson(id: 'c-snacks', name: 'Snacks', parentId: 'c-food'),
        categoryJson(id: 'c-salary', name: 'Salary', kind: 'income'),
      ],
    })
    ..reply('GET', 'budgets', 200, {
      'month': '2026-12',
      'items': [
        if (!empty)
          budgetJson(
            id: 'b1',
            category: {
              'id': 'c-food',
              'name': 'Groceries',
              'icon': null,
              'color': null,
            },
          ),
      ],
      'overall': empty
          ? null
          : budgetJson(
              id: 'b0',
              amount: '20000.00',
              spent: '20500.00',
              remaining: '-500.00',
              percent: '102.50',
              status: 'exceeded',
            ),
    })
    ..on(
      'POST',
      'budgets',
      (request) => FakeResponse(201, budgetJson(id: 'b2')),
    )
    ..reply('DELETE', 'budgets/b1', 204);
  await pumpSpendScopeApp(
    tester,
    backend: session.backend,
    tokenStore: session.store,
    platformBrightness: brightness,
  );
  await openSection(tester, 'Budgets');
  return session.backend;
}

void main() {
  testWidgets('shows each budget with progress in words as well as colour', (
    tester,
  ) async {
    final backend = await openBudgets(tester);

    expect(backend.requestsTo('GET', 'budgets').last.queryParameters, {
      'month': Months.current(),
    });
    expect(find.text('Overall budget'), findsOneWidget);
    expect(
      find.text('₹20,500.00 of ₹20,000.00 · ₹500.00 over'),
      findsOneWidget,
    );
    expect(find.text('Over budget'), findsOneWidget);

    expect(find.text('Groceries'), findsOneWidget);
    expect(find.text('₹4,059.00 of ₹5,000.00 · ₹941.00 left'), findsOneWidget);
    expect(find.text('On track'), findsOneWidget);
    expect(find.text('81.18%'), findsOneWidget);
  });

  testWidgets('adds a budget for a main expense category', (tester) async {
    final backend = await openBudgets(tester, empty: true);

    expect(find.textContaining('No category budgets'), findsOneWidget);
    await tapAndSettle(tester, find.byTooltip('Add budget'));
    await tapAndSettle(tester, find.text('For'));

    // Only main expense categories: not Snacks (a sub-category) or Salary.
    expect(find.text('Snacks'), findsNothing);
    expect(find.text('Salary'), findsNothing);
    await tapAndSettle(tester, find.text('Transport').last);
    await enterField(tester, 'Monthly limit', '3000');
    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Save'));

    expect(backend.lastBody('POST', 'budgets'), {
      'month': Months.current(),
      'amount': '3000.00',
      'repeats_monthly': true,
      'category_id': 'c-transport',
    });
    expect(find.byType(AlertDialog), findsNothing);
  });

  testWidgets('deletes a budget', (tester) async {
    final backend = await openBudgets(tester);

    await tapAndSettle(tester, find.byTooltip('Actions for Groceries'));
    await tapAndSettle(tester, find.text('Delete'));

    expect(backend.requestsTo('DELETE', 'budgets/b1'), hasLength(1));
    expect(find.text('Budget deleted'), findsOneWidget);
  });

  for (final brightness in Brightness.values) {
    testWidgets('accessible in the ${brightness.name} theme', (tester) async {
      final semantics = tester.ensureSemantics();
      await openBudgets(tester, brightness: brightness);

      await expectAccessible(tester);
      semantics.dispose();
    });
  }
}
