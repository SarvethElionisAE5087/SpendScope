import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/widgets/empty_state.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';
import '../../helpers/pump_app.dart';

final Map<String, dynamic> job = incomeSourceJson(
  id: 's1',
  name: 'Day job',
  expectedAmount: '125000.00',
  frequency: 'monthly',
  payDay: 28,
);

Future<FakeBackend> openIncome(
  WidgetTester tester, {
  List<Map<String, dynamic>>? sources,
  Brightness brightness = Brightness.light,
}) async {
  final session = savedSession();
  session.backend
    ..reply('GET', 'income-sources', 200, {
      'items': sources ?? [job],
    })
    ..on(
      'POST',
      'income-sources',
      (_) => FakeResponse(201, incomeSourceJson(id: 's2', name: 'Tutoring')),
    )
    ..on('PATCH', 'income-sources/s1', (_) => FakeResponse(200, job));
  await pumpSpendScopeApp(
    tester,
    backend: session.backend,
    tokenStore: session.store,
    platformBrightness: brightness,
  );
  await openSection(tester, 'More');
  await tapAndSettle(tester, find.widgetWithText(ListTile, 'Income sources'));
  return session.backend;
}

void main() {
  testWidgets('shows sources with the expected amount in en-IN format', (
    tester,
  ) async {
    await openIncome(tester);

    expect(find.text('Day job'), findsOneWidget);
    expect(
      find.text('Salary · ₹1,25,000.00 monthly · pay day 28'),
      findsOneWidget,
    );
  });

  testWidgets('an empty list explains what income sources are for', (
    tester,
  ) async {
    await openIncome(tester, sources: []);

    expect(find.textContaining('No income sources yet'), findsOneWidget);
    expect(
      find.widgetWithText(EmptyState, 'Where your money comes from'),
      findsOneWidget,
    );
  });

  testWidgets('adds a source; amounts are sent as decimal strings', (
    tester,
  ) async {
    final backend = await openIncome(tester);

    await tapAndSettle(tester, find.byTooltip('Add income source'));
    await enterField(tester, 'Name', 'Tutoring');
    await tapAndSettle(tester, find.text('Salary').last);
    await tapAndSettle(tester, find.text('Freelance').last);
    await enterField(tester, 'Expected amount (optional)', '12,000');
    await enterField(tester, 'Pay day of the month (optional)', '5');
    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Save'));

    expect(backend.lastBody('POST', 'income-sources'), {
      'name': 'Tutoring',
      'kind': 'freelance',
      'expected_amount': '12000.00',
      'pay_day': 5,
    });
    expect(find.byType(AlertDialog), findsNothing);
  });

  testWidgets('pay day and amount are checked in the app', (tester) async {
    final backend = await openIncome(tester);

    await tapAndSettle(tester, find.byTooltip('Add income source'));
    await enterField(tester, 'Name', 'Tutoring');
    await enterField(tester, 'Expected amount (optional)', '0');
    await enterField(tester, 'Pay day of the month (optional)', '32');
    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Save'));

    expect(find.text('Enter an amount greater than 0.'), findsOneWidget);
    expect(find.text('Enter a day from 1 to 31.'), findsOneWidget);
    expect(backend.requestsTo('POST', 'income-sources'), isEmpty);
  });

  testWidgets('a source can be marked inactive', (tester) async {
    final backend = await openIncome(tester);

    await tapAndSettle(tester, find.byTooltip('Actions for Day job'));
    await tapAndSettle(tester, find.text('Mark inactive'));

    expect(backend.lastBody('PATCH', 'income-sources/s1'), {
      'is_active': false,
    });
    expect(find.text('Day job marked inactive'), findsOneWidget);
  });

  for (final brightness in Brightness.values) {
    testWidgets('accessible in the ${brightness.name} theme', (tester) async {
      final semantics = tester.ensureSemantics();
      await openIncome(tester, brightness: brightness);

      await expectAccessible(tester);
      semantics.dispose();
    });
  }
}
