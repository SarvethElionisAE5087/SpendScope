import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/formatting/months.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';
import '../../helpers/pump_app.dart';

/// Tall enough that the whole dashboard is built without scrolling.
const Size tallPhone = Size(390, 2600);

Map<String, dynamic> novemberLikeDashboard() => dashboardJson(
  income: '85000.00',
  expense: '19870.50',
  savingsRate: '76.62',
  byCategory: [
    {
      'category_id': 'c-rent',
      'name': 'Rent',
      'icon': 'home',
      'color': '#1E88E5',
      'amount': '15000.00',
      'percent': '75.49',
    },
    {
      'category_id': 'c-food',
      'name': 'Groceries',
      'icon': null,
      'color': null,
      'amount': '4870.50',
      'percent': '24.51',
    },
  ],
  budgets: {'on_track': 1, 'warning': 1, 'exceeded': 1},
  goals: [
    {
      'id': 'g1',
      'name': 'Emergency fund',
      'saved': '32500.00',
      'target': '100000.00',
      'percent': '32.50',
      'status': 'active',
    },
    {
      'id': 'g2',
      'name': 'Goa trip',
      'saved': '20000.00',
      'target': '20000.00',
      'percent': '100.00',
      'status': 'achieved',
    },
  ],
  recent: [
    {
      'id': 't1',
      'type': 'expense',
      'amount': '450.00',
      'occurred_on': '2026-11-29',
      'merchant': 'Fresh Mart',
      'category_name': 'Groceries',
    },
  ],
);

Future<FakeBackend> openDashboard(
  WidgetTester tester, {
  Map<String, dynamic>? dashboard,
  Size size = tallPhone,
  Brightness brightness = Brightness.light,
}) async {
  final session = savedSession();
  if (dashboard != null) {
    session.backend.reply('GET', 'analytics/dashboard', 200, dashboard);
  }
  await pumpSpendScopeApp(
    tester,
    backend: session.backend,
    tokenStore: session.store,
    size: size,
    platformBrightness: brightness,
  );
  return session.backend;
}

void main() {
  testWidgets('signing in lands on the dashboard for this month', (
    tester,
  ) async {
    final backend = await openDashboard(tester);

    expect(homeScreen(), findsOneWidget);
    expect(
      backend.requestsTo('GET', 'analytics/dashboard').single.queryParameters,
      {'month': Months.current()},
    );
    expect(find.text(Months.label(Months.current())), findsOneWidget);
  });

  testWidgets('shows totals, categories, budgets, goals and recent activity', (
    tester,
  ) async {
    final semantics = tester.ensureSemantics();
    await openDashboard(tester, dashboard: novemberLikeDashboard());

    expect(find.text('₹85,000.00'), findsOneWidget);
    expect(find.text('₹19,870.50'), findsOneWidget);
    expect(find.text('76.62%'), findsOneWidget);

    expect(find.text('Rent'), findsOneWidget);
    expect(find.text('₹15,000.00'), findsOneWidget);
    expect(find.text('24.51%'), findsOneWidget);
    expect(
      find.bySemanticsLabel(RegExp('^Spending by category: Rent ₹15,000.00')),
      findsOneWidget,
    );

    expect(
      find.text('1 on track · 1 near the limit · 1 over budget'),
      findsOneWidget,
    );
    expect(
      find.text('Emergency fund: ₹32,500.00 of ₹1,00,000.00'),
      findsOneWidget,
    );
    expect(find.text('In progress'), findsOneWidget);
    expect(find.text('Achieved'), findsOneWidget, reason: 'the Goa trip');
    expect(find.text('Fresh Mart'), findsOneWidget);
    expect(find.text('−₹450.00'), findsOneWidget);
    semantics.dispose();
  });

  testWidgets('a new user is asked to add their first expense', (tester) async {
    await openDashboard(tester);

    expect(find.text('–'), findsOneWidget, reason: 'no savings rate');
    await tapAndSettle(
      tester,
      find.widgetWithText(FilledButton, 'Add your first expense'),
    );
    expect(find.widgetWithText(AppBar, 'Add transaction'), findsOneWidget);
  });

  testWidgets('the month switcher loads other months', (tester) async {
    final backend = await openDashboard(tester);

    await tapAndSettle(tester, find.byTooltip('Previous month'));

    expect(
      backend.requestsTo('GET', 'analytics/dashboard').last.queryParameters,
      {'month': Months.add(Months.current(), -1)},
    );
  });

  testWidgets('wide windows use the navigation rail and no + button', (
    tester,
  ) async {
    await openDashboard(tester, size: desktopSize);

    expect(find.byType(NavigationRail), findsOneWidget);
    expect(find.byType(FloatingActionButton), findsNothing);
  });

  for (final brightness in Brightness.values) {
    testWidgets('accessible in the ${brightness.name} theme', (tester) async {
      final semantics = tester.ensureSemantics();
      await openDashboard(
        tester,
        dashboard: novemberLikeDashboard(),
        brightness: brightness,
      );

      await expectAccessible(tester);
      semantics.dispose();
    });
  }
}
