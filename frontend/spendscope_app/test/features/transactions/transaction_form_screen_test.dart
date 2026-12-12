import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/formatting/dates.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';
import '../../helpers/pump_app.dart';

final Map<String, dynamic> food = categoryJson(id: 'c-food', name: 'Food');
final Map<String, dynamic> snacks = categoryJson(
  id: 'c-snacks',
  name: 'Snacks',
  parentId: 'c-food',
);
final Map<String, dynamic> bonus = categoryJson(
  id: 'c-bonus',
  name: 'Bonus',
  kind: 'income',
);

final Map<String, dynamic> existing = transactionJson(
  id: 't1',
  amount: '450.00',
  occurredOn: '2026-11-29',
  category: food,
  merchant: 'Fresh Mart',
  note: 'Weekly',
);

Future<FakeBackend> openForm(WidgetTester tester, {bool edit = false}) async {
  final session = savedSession();
  session.backend
    ..reply('GET', 'categories', 200, {
      'items': [food, snacks, bonus],
    })
    ..reply('GET', 'income-sources', 200, {
      'items': [incomeSourceJson(id: 's1', name: 'Day job')],
    })
    ..reply('GET', 'transactions', 200, pageJson(edit ? [existing] : []))
    ..reply('GET', 'transactions/t1', 200, existing)
    ..on(
      'POST',
      'transactions',
      (request) =>
          FakeResponse(201, transactionJson(id: 'new', category: food)),
    )
    ..on('PATCH', 'transactions/t1', (request) => FakeResponse(200, existing))
    ..reply('DELETE', 'transactions/t1', 204);
  await pumpSpendScopeApp(
    tester,
    backend: session.backend,
    tokenStore: session.store,
  );
  if (edit) {
    await openSection(tester, 'Transactions');
    await tapAndSettle(tester, find.text('Fresh Mart'));
  } else {
    await tapAndSettle(tester, find.byTooltip('Add transaction'));
  }
  return session.backend;
}

Future<void> choose(WidgetTester tester, String field, String option) async {
  await tapAndSettle(tester, find.text(field));
  await tapAndSettle(tester, find.text(option).last);
}

Future<void> save(WidgetTester tester) =>
    tapAndSettle(tester, find.widgetWithText(FilledButton, 'Save'));

void main() {
  testWidgets(
    'adds an expense with an idempotency key and returns to the list',
    (tester) async {
      final backend = await openForm(tester);
      final listLoads = backend.requestsTo('GET', 'transactions').length;

      await enterField(tester, 'Amount', '1,250.5');
      await choose(tester, 'Category', 'Food › Snacks');
      await enterField(tester, 'Merchant (optional)', '  Fresh Mart ');
      await save(tester);

      final post = backend.requestsTo('POST', 'transactions').single;
      expect(post.data, {
        'type': 'expense',
        'amount': '1250.50',
        'occurred_on': Dates.toApi(Dates.today()),
        'category_id': 'c-snacks',
        'merchant': 'Fresh Mart',
      });
      expect(
        post.headers['Idempotency-Key'],
        matches(RegExp(r'^[0-9a-f]{32}$')),
      );
      expect(transactionsScreen(), findsOneWidget);
      expect(find.text('Expense added'), findsOneWidget);
      // The SnackBar lifts the + button instead of covering it (phones).
      expect(
        tester.getRect(find.byType(FloatingActionButton)).bottom,
        lessThanOrEqualTo(tester.getRect(find.byType(SnackBar)).top),
      );
      expect(
        backend.requestsTo('GET', 'transactions').length,
        greaterThan(listLoads),
      );
    },
  );

  testWidgets('an amount and, for an expense, a category are required', (
    tester,
  ) async {
    final backend = await openForm(tester);

    await save(tester);
    expect(find.text('Enter an amount.'), findsOneWidget);
    expect(find.text('Choose a category for an expense.'), findsOneWidget);

    await enterField(tester, 'Amount', '12.345');
    expect(find.textContaining('at most 2 decimals'), findsOneWidget);
    expect(backend.requestsTo('POST', 'transactions'), isEmpty);
  });

  testWidgets('a retried save reuses its idempotency key', (tester) async {
    final backend = await openForm(tester);
    await enterField(tester, 'Amount', '99');
    await choose(tester, 'Category', 'Food');

    backend.offline = true;
    await save(tester);
    expect(find.textContaining("Can't reach SpendScope"), findsOneWidget);
    backend.offline = false;
    await save(tester);

    final keys = backend
        .requestsTo('POST', 'transactions')
        .map((r) => r.headers['Idempotency-Key'])
        .toList();
    expect(keys, hasLength(2));
    expect(keys.first, keys.last); // the backend returns the original
  });

  testWidgets('income: category optional, income source offered', (
    tester,
  ) async {
    final backend = await openForm(tester);

    await tapAndSettle(tester, find.text('Income'));
    await enterField(tester, 'Amount', '45000');
    await choose(tester, 'Income source (optional)', 'Day job');
    await save(tester);

    expect(backend.lastBody('POST', 'transactions'), {
      'type': 'income',
      'amount': '45000.00',
      'occurred_on': Dates.toApi(Dates.today()),
      'income_source_id': 's1',
    });
  });

  testWidgets('switching type drops a category of the other kind', (
    tester,
  ) async {
    await openForm(tester);
    await choose(tester, 'Category', 'Food');

    await tapAndSettle(tester, find.text('Income'));

    expect(find.text('Food'), findsNothing);
    expect(find.text('Category (optional)'), findsOneWidget);
  });

  testWidgets('a server field error appears on its field', (tester) async {
    final backend = await openForm(tester);
    backend.on(
      'POST',
      'transactions',
      (_) => FakeResponse.problem(
        422,
        'validation_error',
        errors: [
          {
            'field': 'occurred_on',
            'message': 'The date can be at most one year in the future.',
          },
        ],
      ),
    );
    await enterField(tester, 'Amount', '10');
    await choose(tester, 'Category', 'Food');

    await save(tester);

    expect(
      find.text('The date can be at most one year in the future.'),
      findsOneWidget,
    );
  });

  testWidgets('editing sends only the fields that changed', (tester) async {
    final backend = await openForm(tester, edit: true);
    expect(find.widgetWithText(AppBar, 'Edit transaction'), findsOneWidget);

    await enterField(tester, 'Note (optional)', '');
    await enterField(tester, 'Amount', '475.50');
    await save(tester);

    expect(backend.lastBody('PATCH', 'transactions/t1'), {
      'amount': '475.50',
      'note': null, // cleared
    });
    expect(find.text('Expense updated'), findsOneWidget);
  });

  testWidgets('delete works at once and Undo brings the transaction back', (
    tester,
  ) async {
    final backend = await openForm(tester, edit: true);

    await tapAndSettle(tester, find.byTooltip('Delete'));
    expect(backend.requestsTo('DELETE', 'transactions/t1'), hasLength(1));
    expect(transactionsScreen(), findsOneWidget);
    expect(find.text('Transaction deleted'), findsOneWidget);

    await tapAndSettle(tester, find.text('Undo'));

    expect(backend.lastBody('POST', 'transactions'), {
      'type': 'expense',
      'amount': '450.00',
      'occurred_on': '2026-11-29',
      'category_id': 'c-food',
      'merchant': 'Fresh Mart',
      'note': 'Weekly',
    });
  });

  testWidgets('Delete appears when the transaction is the last to load', (
    tester,
  ) async {
    // As on a device: categories and profile are ready first, so nothing
    // else redraws the screen once the transaction arrives.
    final backend = await openForm(tester, edit: true);
    await tapAndSettle(tester, find.byType(BackButton));
    final release = backend.hold('GET', 'transactions/t1');

    await tester.tap(find.text('Fresh Mart'));
    await tester.pump();
    await tester.pump(const Duration(seconds: 1));
    expect(find.widgetWithText(AppBar, 'Edit transaction'), findsOneWidget);
    expect(find.byTooltip('Delete'), findsNothing);

    release.complete();
    await tester.pumpAndSettle();

    expect(find.byTooltip('Delete'), findsOneWidget);
  });

  for (final brightness in Brightness.values) {
    testWidgets('accessible in the ${brightness.name} theme', (tester) async {
      final semantics = tester.ensureSemantics();
      final session = savedSession();
      session.backend.reply('GET', 'categories', 200, {
        'items': [food],
      });
      await pumpSpendScopeApp(
        tester,
        backend: session.backend,
        tokenStore: session.store,
        platformBrightness: brightness,
      );
      await tapAndSettle(tester, find.byTooltip('Add transaction'));

      await expectAccessible(tester);
      semantics.dispose();
    });
  }
}
