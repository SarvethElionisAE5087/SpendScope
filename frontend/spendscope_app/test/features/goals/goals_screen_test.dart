import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/formatting/dates.dart';

import 'package:spendscope_app/core/widgets/empty_state.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';
import '../../helpers/pump_app.dart';

final Map<String, dynamic> fund = goalJson(saved: '32500.00', percent: '32.50');

Future<FakeBackend> openGoals(
  WidgetTester tester, {
  bool empty = false,
  Brightness brightness = Brightness.light,
}) async {
  final session = savedSession();
  session.backend
    ..reply('GET', 'goals', 200, {
      'items': [if (!empty) fund],
    })
    ..reply('GET', 'goals/g1', 200, fund)
    ..reply('GET', 'goals/g1/contributions', 200, {
      'items': [
        {
          'id': 'k1',
          'goal_id': 'g1',
          'amount': '32500.00',
          'contributed_on': '2026-11-30',
          'note': 'Bonus',
        },
      ],
    })
    ..on('POST', 'goals', (request) => FakeResponse(201, goalJson(id: 'g2')))
    ..on(
      'POST',
      'goals/g1/contributions',
      (request) => FakeResponse(201, {'id': 'k2'}),
    )
    ..reply('DELETE', 'goals/g1/contributions/k1', 204);
  await pumpSpendScopeApp(
    tester,
    backend: session.backend,
    tokenStore: session.store,
    platformBrightness: brightness,
  );
  await openSection(tester, 'Goals');
  return session.backend;
}

void main() {
  testWidgets('lists goals with progress', (tester) async {
    await openGoals(tester);

    expect(find.text('Emergency fund'), findsOneWidget);
    expect(find.text('₹32,500.00 of ₹1,00,000.00'), findsOneWidget);
    expect(find.text('In progress'), findsOneWidget);
    expect(find.text('32.50%'), findsOneWidget);
  });

  testWidgets('adds a goal', (tester) async {
    final backend = await openGoals(tester, empty: true);

    expect(find.textContaining('No savings goals yet'), findsOneWidget);
    await tapAndSettle(tester, find.byTooltip('Add goal'));
    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Save'));
    expect(find.text('Enter a name, like "Emergency fund".'), findsOneWidget);

    await enterField(tester, 'Name', ' Trip to Goa ');
    await enterField(tester, 'Target amount', '50000');
    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Save'));

    expect(backend.lastBody('POST', 'goals'), {
      'name': 'Trip to Goa',
      'target_amount': '50000.00',
    });
    expect(find.byType(AlertDialog), findsNothing);
  });

  testWidgets('a goal without entries says nothing is saved yet', (
    tester,
  ) async {
    final backend = await openGoals(tester);
    backend.reply('GET', 'goals/g1/contributions', 200, {'items': <Object>[]});

    await tapAndSettle(tester, find.text('Emergency fund'));

    expect(
      find.widgetWithText(EmptyState, 'Nothing saved yet'),
      findsOneWidget,
    );
  });

  testWidgets('adds and withdraws money from a goal', (tester) async {
    final backend = await openGoals(tester);

    await tapAndSettle(tester, find.text('Emergency fund'));
    expect(find.text('Added ₹32,500.00'), findsOneWidget);
    // The page starts just below the app bar, not in the middle.
    expect(
      tester.getTopLeft(find.text('₹32,500.00 of ₹1,00,000.00')).dy,
      lessThan(tester.getBottomLeft(find.byType(AppBar)).dy + 40),
    );

    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Add money'));
    await enterField(tester, 'Amount', '1000');
    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Add'));
    expect(backend.lastBody('POST', 'goals/g1/contributions'), {
      'amount': '1000.00',
      'contributed_on': Dates.toApi(Dates.today()),
    });

    await tapAndSettle(tester, find.widgetWithText(OutlinedButton, 'Withdraw'));
    await enterField(tester, 'Amount', '500');
    await enterField(tester, 'Note (optional)', 'Repairs');
    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Withdraw'));
    expect(backend.lastBody('POST', 'goals/g1/contributions'), {
      'amount': '-500.00',
      'contributed_on': Dates.toApi(Dates.today()),
      'note': 'Repairs',
    });

    await tapAndSettle(tester, find.byTooltip('Remove this entry'));
    expect(
      backend.requestsTo('DELETE', 'goals/g1/contributions/k1'),
      hasLength(1),
    );
  });

  for (final brightness in Brightness.values) {
    testWidgets('accessible in the ${brightness.name} theme', (tester) async {
      final semantics = tester.ensureSemantics();
      await openGoals(tester, brightness: brightness);

      await expectAccessible(tester);
      semantics.dispose();
    });
  }
}
