// Transactions drafted by the AI assistant (T-522): the card under an answer,
// checking the draft in the pre-filled transaction form, and saving it.
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';
import '../../helpers/pump_app.dart';

final Map<String, dynamic> kirana = categoryJson(
  id: 'c-kirana',
  name: 'Kirana',
);

Map<String, dynamic> chatWith(List<Map<String, dynamic>> drafts) => {
  ...conversationJson(title: 'Spent 450 on kirana at Fresh Mart'),
  'messages': [
    chatMessageJson(
      id: 'm1',
      role: 'user',
      content: 'Spent 450 on kirana at Fresh Mart',
    ),
    chatMessageJson(
      id: 'm2',
      role: 'assistant',
      content: 'Here is a draft. Check it and tap Save to add it.',
      drafts: drafts,
    ),
  ],
};

/// Signs in and opens the chat "c1", whose answer holds [drafts]. Saving the
/// draft "d1" marks it saved with the amount sent on the fake server, as the
/// real one does.
Future<FakeBackend> openChat(
  WidgetTester tester, {
  List<Map<String, dynamic>>? drafts,
  Size size = phoneSize,
  Brightness brightness = Brightness.light,
}) async {
  final session = savedSession();
  var current =
      drafts ?? [draftJson(category: kirana, occurredOn: '2026-11-28')];
  session.backend
    ..reply('GET', 'categories', 200, {
      'items': [kirana],
    })
    ..reply('GET', 'assistant/consent', 200, aiConsentJson(enabled: true))
    ..reply('GET', 'assistant/usage', 200, aiUsageJson(asked: 1))
    ..reply('GET', 'assistant/conversations', 200, {
      'items': [conversationJson(title: 'Spent 450 on kirana at Fresh Mart')],
    })
    ..on(
      'GET',
      'assistant/conversations/c1',
      (_) => FakeResponse(200, chatWith(current)),
    )
    ..on('POST', 'assistant/messages/d1/confirm', (request) {
      current = [
        for (final draft in current)
          draft['id'] == 'd1'
              ? {
                  ...draft,
                  'amount': (request.data as Map<String, dynamic>)['amount'],
                  'status': 'confirmed',
                  'transaction_id': 't9',
                }
              : draft,
      ];
      return FakeResponse(
        201,
        transactionJson(id: 't9', amount: '500.00', category: kirana),
      );
    })
    ..reply(
      'GET',
      'transactions/t9',
      200,
      transactionJson(id: 't9', amount: '500.00', category: kirana),
    );
  await pumpSpendScopeApp(
    tester,
    size: size,
    platformBrightness: brightness,
    backend: session.backend,
    tokenStore: session.store,
  );
  await openSection(tester, 'More');
  await tapAndSettle(tester, find.widgetWithText(ListTile, 'AI assistant'));
  await tapAndSettle(tester, find.text('Spent 450 on kirana at Fresh Mart'));
  return session.backend;
}

String amountIn(WidgetTester tester) =>
    tester.widget<TextFormField>(fieldLabelled('Amount')).controller!.text;

void main() {
  testWidgets('a draft shows under its answer, not saved', (tester) async {
    await openChat(tester);

    expect(find.text('Expense draft, not saved yet'), findsOneWidget);
    expect(find.text('₹450.00'), findsOneWidget);
    expect(find.text('28 Nov 2026 · Kirana · Fresh Mart'), findsOneWidget);
    expect(
      find.widgetWithText(FilledButton, 'Review and save'),
      findsOneWidget,
    );
  });

  testWidgets('review opens the pre-filled form; saving updates the card', (
    tester,
  ) async {
    final backend = await openChat(tester);

    await tapAndSettle(tester, find.text('Review and save'));

    expect(find.widgetWithText(AppBar, 'Check draft'), findsOneWidget);
    expect(find.textContaining('Drafted by the AI assistant'), findsOneWidget);
    expect(amountIn(tester), '450.00');
    expect(
      tester
          .widget<TextFormField>(fieldLabelled('Merchant (optional)'))
          .controller!
          .text,
      'Fresh Mart',
    );
    expect(find.text('28 Nov 2026'), findsOneWidget);
    expect(find.text('Kirana'), findsOneWidget);
    expect(
      backend.requestsTo('POST', 'assistant/messages/d1/confirm'),
      isEmpty,
    );

    // The user corrects the amount and adds a note before saving.
    await enterField(tester, 'Amount', '500');
    await enterField(tester, 'Note (optional)', 'Weekly shop');
    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Save'));

    expect(backend.lastBody('POST', 'assistant/messages/d1/confirm'), {
      'type': 'expense',
      'amount': '500.00',
      'occurred_on': '2026-11-28',
      'category_id': 'c-kirana',
      'merchant': 'Fresh Mart',
      'note': 'Weekly shop',
    });
    expect(find.text('Expense added from the chat'), findsOneWidget);
    // Back in the chat, which now shows the draft as saved, with the amount
    // saved rather than the one drafted.
    expect(find.text('Expense saved'), findsOneWidget);
    expect(find.text('₹500.00'), findsOneWidget);
    expect(find.text('₹450.00'), findsNothing);
    expect(find.text('View transaction'), findsOneWidget);
    expect(find.text('Review and save'), findsNothing);
  });

  testWidgets('leaving the form saves nothing', (tester) async {
    final backend = await openChat(tester);

    await tapAndSettle(tester, find.text('Review and save'));
    await tapAndSettle(tester, find.byType(BackButton));

    expect(find.text('Expense draft, not saved yet'), findsOneWidget);
    expect(
      backend.requestsTo('POST', 'assistant/messages/d1/confirm'),
      isEmpty,
    );
  });

  testWidgets('a draft without a category asks for one', (tester) async {
    final backend = await openChat(
      tester,
      drafts: [draftJson(occurredOn: '2026-11-28', merchant: null)],
    );

    expect(find.text('28 Nov 2026 · No category'), findsOneWidget);
    await tapAndSettle(tester, find.text('Review and save'));
    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Save'));

    expect(find.text('Choose a category for an expense.'), findsOneWidget);
    expect(
      backend.requestsTo('POST', 'assistant/messages/d1/confirm'),
      isEmpty,
    );
  });

  testWidgets('a draft saved elsewhere says so', (tester) async {
    final backend = await openChat(tester);
    backend.on(
      'POST',
      'assistant/messages/d1/confirm',
      (_) => FakeResponse.problem(
        409,
        'draft_already_confirmed',
        detail: 'This draft is already saved as a transaction.',
      ),
    );

    await tapAndSettle(tester, find.text('Review and save'));
    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Save'));

    expect(
      find.text('This draft is already saved as a transaction.'),
      findsOneWidget,
    );
    expect(find.widgetWithText(AppBar, 'Check draft'), findsOneWidget);
  });

  testWidgets('a saved draft links to its transaction', (tester) async {
    await openChat(
      tester,
      drafts: [
        draftJson(
          category: kirana,
          occurredOn: '2026-11-28',
          status: 'confirmed',
          transactionId: 't9',
        ),
      ],
    );

    expect(find.text('Expense saved'), findsOneWidget);
    await tapAndSettle(tester, find.text('View transaction'));

    expect(find.widgetWithText(AppBar, 'Edit transaction'), findsOneWidget);
    expect(amountIn(tester), '500.00');
  });

  testWidgets('a saved draft whose transaction was deleted has no link', (
    tester,
  ) async {
    await openChat(
      tester,
      drafts: [draftJson(category: kirana, status: 'confirmed')],
    );

    expect(find.text('Expense saved'), findsOneWidget);
    expect(find.text('View transaction'), findsNothing);
  });

  for (final brightness in Brightness.values) {
    testWidgets('draft card and form accessible in the ${brightness.name} '
        'theme', (tester) async {
      final semantics = tester.ensureSemantics();
      await openChat(tester, brightness: brightness);
      await expectAccessible(tester);
      await tapAndSettle(tester, find.text('Review and save'));
      await expectAccessible(tester);
      semantics.dispose();
    });
  }
}
