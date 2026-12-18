import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/features/assistant/data/assistant_api.dart';
import 'package:spendscope_app/features/assistant/presentation/assistant_parts.dart';
import 'package:spendscope_app/features/assistant/presentation/chat_parts.dart';

import 'package:spendscope_app/core/widgets/empty_state.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';
import '../../helpers/pump_app.dart';

const String question = 'How much did I spend on food last month?';
const String answer =
    'In November 2026 you spent ₹6,240.00 on Food & Dining, up from '
    '₹5,130.00 in October.';

final List<Map<String, dynamic>> history = [
  chatMessageJson(
    id: 'm1',
    role: 'user',
    content: 'How much did I spend on food?',
  ),
  chatMessageJson(
    id: 'm2',
    role: 'assistant',
    content: 'This month you spent ₹2,100.00 on Food & Dining.',
    sources: [
      {
        'tool': 'get_budget_status',
        'arguments': {'month': '2026-12'},
      },
    ],
  ),
];

Map<String, dynamic> answerJson({int asked = 5}) => {
  'question': chatMessageJson(id: 'q1', role: 'user', content: question),
  'message': chatMessageJson(
    id: 'a1',
    role: 'assistant',
    content: answer,
    sources: [
      {
        'tool': 'get_category_breakdown',
        'arguments': {'start_date': '2026-11-01', 'end_date': '2026-11-30'},
      },
    ],
  ),
  'usage': aiUsageJson(asked: asked),
};

/// Signs in and opens More → AI assistant. The fake server keeps the consent
/// state, so turning the assistant on or off changes what it reports next.
Future<FakeBackend> openAssistant(
  WidgetTester tester, {
  Map<String, dynamic>? consent,
  List<Map<String, dynamic>> conversations = const [],
  int asked = 4,
  Size size = phoneSize,
  Brightness brightness = Brightness.light,
}) async {
  final session = savedSession();
  var state = consent ?? aiConsentJson(enabled: true);
  session.backend
    ..on('GET', 'assistant/consent', (_) => FakeResponse(200, state))
    ..on('POST', 'assistant/consent', (request) {
      final enabled = (request.data as Map<String, dynamic>)['enabled'];
      state = aiConsentJson(
        enabled: enabled as bool,
        current: state['current_version'] as String,
      );
      return FakeResponse(200, state);
    })
    ..reply('GET', 'assistant/usage', 200, aiUsageJson(asked: asked))
    ..reply('GET', 'assistant/conversations', 200, {'items': conversations})
    ..reply('GET', 'assistant/conversations/c1', 200, {
      ...conversationJson(),
      'messages': history,
    })
    ..reply('DELETE', 'assistant/conversations/c1', 204)
    ..reply(
      'POST',
      'assistant/conversations',
      201,
      conversationJson(title: null),
    )
    ..reply(
      'POST',
      'assistant/conversations/c1/messages',
      201,
      answerJson(asked: asked + 1),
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
  return session.backend;
}

/// Scrolls the screen's list until [finder] is built and visible.
Future<void> scrollTo(WidgetTester tester, Finder finder) => tester
    .scrollUntilVisible(finder, 200, scrollable: find.byType(Scrollable).first);

Finder get consentSwitch => find.byType(SwitchListTile);

Future<void> openNewChat(WidgetTester tester) =>
    tapAndSettle(tester, find.widgetWithText(FloatingActionButton, 'New chat'));

Future<void> ask(WidgetTester tester, String text) async {
  await tester.enterText(find.widgetWithText(TextField, 'Your question'), text);
  await tapAndSettle(tester, find.byTooltip('Send'));
}

void main() {
  group('consent', () {
    testWidgets('shows what is shared before the assistant is turned on', (
      tester,
    ) async {
      final backend = await openAssistant(tester, consent: aiConsentJson());

      expect(find.text('Ask about your money'), findsOneWidget);
      expect(find.byType(FloatingActionButton), findsNothing);
      expect(backend.requestsTo('GET', 'assistant/conversations'), isEmpty);

      await tapAndSettle(tester, find.text('Set up the assistant'));
      expect(find.text('Sent to the AI provider'), findsOneWidget);
      await scrollTo(tester, find.text('Never sent'));
      expect(
        find.text('Notes on your transactions and goal contributions'),
        findsOneWidget,
      );
      expect(
        find.text(
          'Your saved transactions one by one, and their merchants and payees',
        ),
        findsOneWidget,
      );
      await scrollTo(tester, find.text('Consent text version 2026-12-13'));
      expect(tester.widget<SwitchListTile>(consentSwitch).value, isFalse);
      expect(backend.requestsTo('POST', 'assistant/consent'), isEmpty);

      await tapAndSettle(tester, consentSwitch);

      expect(backend.lastBody('POST', 'assistant/consent'), {
        'enabled': true,
        'consent_version': '2026-12-13',
      });
      expect(find.text('AI assistant turned on'), findsOneWidget);
      // Back on the assistant, now with today's questions and no chats.
      expect(find.text('26 of 30 questions left today'), findsOneWidget);
      expect(find.textContaining('No chats yet'), findsOneWidget);
      expect(
        find.widgetWithText(EmptyState, 'Ask your first question'),
        findsOneWidget,
      );
      expect(
        find.widgetWithText(FloatingActionButton, 'New chat'),
        findsOneWidget,
      );
    });

    testWidgets('warns that turning off deletes every chat', (tester) async {
      final backend = await openAssistant(
        tester,
        conversations: [conversationJson()],
      );

      await tapAndSettle(tester, find.byTooltip('Privacy and settings'));
      await scrollTo(tester, consentSwitch);
      expect(tester.widget<SwitchListTile>(consentSwitch).value, isTrue);
      expect(find.textContaining('On since 9 Dec 2026'), findsOneWidget);

      await tapAndSettle(tester, consentSwitch);
      expect(find.text('Turn off the AI assistant?'), findsOneWidget);
      expect(
        find.textContaining('All your AI chats will be deleted at once'),
        findsOneWidget,
      );
      await tapAndSettle(tester, find.text('Cancel'));
      expect(backend.requestsTo('POST', 'assistant/consent'), isEmpty);
      expect(tester.widget<SwitchListTile>(consentSwitch).value, isTrue);

      await tapAndSettle(tester, consentSwitch);
      await tapAndSettle(tester, find.text('Turn off and delete'));

      expect(backend.lastBody('POST', 'assistant/consent'), {'enabled': false});
      expect(
        find.text('AI assistant turned off. Your chats were deleted.'),
        findsOneWidget,
      );
      expect(tester.widget<SwitchListTile>(consentSwitch).value, isFalse);
    });

    testWidgets('asks again after the consent text changes', (tester) async {
      await openAssistant(tester, consent: aiConsentJson(version: '2026-01'));

      expect(find.textContaining('terms have changed'), findsOneWidget);
      await tapAndSettle(tester, find.text('Review the changes'));
      expect(
        find.textContaining('since you agreed to version 2026-01'),
        findsOneWidget,
      );
      await scrollTo(tester, consentSwitch);
      expect(tester.widget<SwitchListTile>(consentSwitch).value, isFalse);
      expect(tester.widget<SwitchListTile>(consentSwitch).onChanged, isNotNull);
    });

    testWidgets('cannot agree to a consent text this app cannot show', (
      tester,
    ) async {
      await openAssistant(tester, consent: aiConsentJson(current: '2027-03'));

      await tapAndSettle(tester, find.text('Set up the assistant'));
      await scrollTo(tester, find.textContaining('Update SpendScope'));
      expect(tester.widget<SwitchListTile>(consentSwitch).onChanged, isNull);
    });
  });

  group('chats', () {
    testWidgets('lists chats and opens one with its history', (tester) async {
      await openAssistant(
        tester,
        conversations: [
          conversationJson(),
          conversationJson(id: 'c2', title: null),
        ],
      );

      expect(find.text('26 of 30 questions left today'), findsOneWidget);
      expect(find.text('How much did I spend on food?'), findsOneWidget);
      expect(find.widgetWithText(ListTile, 'New chat'), findsOneWidget);

      await tapAndSettle(tester, find.text('How much did I spend on food?'));

      expect(
        find.widgetWithText(AppBar, 'How much did I spend on food?'),
        findsOneWidget,
      );
      expect(
        find.text('This month you spent ₹2,100.00 on Food & Dining.'),
        findsOneWidget,
      );
      // What an earlier answer looked up is kept with it.
      expect(find.text('Looked up: Budgets, December 2026'), findsOneWidget);
      expect(find.text('26 of 30 questions left today'), findsOneWidget);
    });

    testWidgets('deletes a chat after confirming', (tester) async {
      final backend = await openAssistant(
        tester,
        conversations: [conversationJson()],
      );

      await tapAndSettle(tester, find.byTooltip('Delete chat'));
      expect(find.text('Delete this chat?'), findsOneWidget);
      await tapAndSettle(tester, find.text('Delete'));

      expect(
        backend.requestsTo('DELETE', 'assistant/conversations/c1'),
        hasLength(1),
      );
      expect(find.text('Chat deleted'), findsOneWidget);
    });

    testWidgets('asks a question in a new chat', (tester) async {
      final backend = await openAssistant(tester);

      await openNewChat(tester);
      expect(find.widgetWithText(AppBar, 'New chat'), findsOneWidget);
      expect(find.text('Am I within my budgets this month?'), findsOneWidget);
      await ask(tester, '  $question  ');

      expect(
        backend.requestsTo('POST', 'assistant/conversations'),
        hasLength(1),
      );
      expect(backend.lastBody('POST', 'assistant/conversations/c1/messages'), {
        'content': question,
      });
      // The question as a bubble, and as the chat's title.
      expect(
        find.descendant(
          of: find.byType(ListView),
          matching: find.text(question),
        ),
        findsOneWidget,
      );
      expect(find.text(answer), findsOneWidget);
      expect(
        find.text('Looked up: Spending by category, 1 Nov 2026 – 30 Nov 2026'),
        findsOneWidget,
      );
      expect(find.text('25 of 30 questions left today'), findsOneWidget);
      expect(find.widgetWithText(AppBar, question), findsOneWidget);
      expect(find.byTooltip('Delete chat'), findsOneWidget);
    });

    testWidgets('a suggestion is asked as it is', (tester) async {
      final backend = await openAssistant(tester);

      await openNewChat(tester);
      await tapAndSettle(tester, find.text('How are my savings goals doing?'));

      expect(backend.lastBody('POST', 'assistant/conversations/c1/messages'), {
        'content': 'How are my savings goals doing?',
      });
    });

    testWidgets('follow-up questions sit under the latest answer only', (
      tester,
    ) async {
      final backend = await openAssistant(
        tester,
        conversations: [conversationJson()],
      );
      await tapAndSettle(tester, find.text('How much did I spend on food?'));

      // The opened chat ends with an answer about December's budgets.
      const december = 'How does December 2026 compare with November 2026?';
      Finder followUp(String text) => find.widgetWithText(OutlinedButton, text);
      expect(followUp(december), findsOneWidget);

      await tapAndSettle(tester, followUp(december));

      expect(backend.lastBody('POST', 'assistant/conversations/c1/messages'), {
        'content': december,
      });
      // Now under the new answer, about November's categories, and only there.
      expect(followUp(december), findsNothing);
      expect(
        followUp('How does November 2026 compare with October 2026?'),
        findsOneWidget,
      );
      expect(followUp('Am I within my budgets this month?'), findsOneWidget);
    });

    testWidgets('no follow-up questions once the day is used up', (
      tester,
    ) async {
      await openAssistant(
        tester,
        asked: 30,
        conversations: [conversationJson()],
      );

      await tapAndSettle(tester, find.text('How much did I spend on food?'));

      expect(find.byType(OutlinedButton), findsNothing);
    });

    testWidgets('an answer shows bold and bullets, never the asterisks', (
      tester,
    ) async {
      final backend = await openAssistant(tester);
      backend.reply('POST', 'assistant/conversations/c1/messages', 201, {
        ...answerJson(),
        'message': chatMessageJson(
          id: 'a1',
          role: 'assistant',
          content:
              'You spent **₹2,000.00** in November 2026.\n- Food: ₹1,500.00',
        ),
      });

      await openNewChat(tester);
      await ask(tester, question);

      expect(
        find.text('You spent ₹2,000.00 in November 2026.\n• Food: ₹1,500.00'),
        findsOneWidget,
      );
      expect(find.textContaining('**'), findsNothing);
    });

    testWidgets('a used-up day blocks the question box', (tester) async {
      await openAssistant(tester, asked: 30);

      await openNewChat(tester);

      expect(find.text('No questions left today'), findsOneWidget);
      expect(tester.widget<TextField>(find.byType(TextField)).enabled, isFalse);
    });

    testWidgets('a chat that no longer exists says so', (tester) async {
      await openAssistant(tester);

      GoRouter.of(tester.element(find.byType(Scaffold).first))
          .push(AppRoutes.chat('gone'));
      await tester.pumpAndSettle();

      expect(find.text('This chat no longer exists.'), findsOneWidget);
      expect(find.text('Try again'), findsOneWidget);
    });
  });

  group('errors when asking', () {
    final cases = <String, ({FakeResponse response, String message})>{
      'daily limit': (
        response: FakeResponse.problem(
          429,
          'ai_daily_limit_reached',
          headers: {'Retry-After': '3600'},
        ),
        message:
            'You have asked 30 questions today, the daily limit. The '
            'assistant is available again tomorrow.',
      ),
      'spending cap': (
        response: FakeResponse.problem(503, 'ai_unavailable_today'),
        message:
            'The assistant has reached its limit for today. Please try '
            'again tomorrow.',
      ),
      'turned off elsewhere': (
        response: FakeResponse.problem(403, 'ai_not_enabled'),
        message: 'The AI assistant is off. Turn it on to ask questions.',
      ),
    };
    for (final MapEntry(key: name, value: error) in cases.entries) {
      testWidgets('$name: says why and keeps the question', (tester) async {
        final backend = await openAssistant(tester);
        backend.on(
          'POST',
          'assistant/conversations/c1/messages',
          (_) => error.response,
        );

        await openNewChat(tester);
        await ask(tester, question);

        expect(find.text(error.message), findsOneWidget);
        final field = tester.widget<TextField>(find.byType(TextField));
        expect(field.controller!.text, question);
        expect(field.enabled, isFalse);
      });
    }

    testWidgets('turned off elsewhere: offers to turn it on', (tester) async {
      final backend = await openAssistant(tester);
      backend.on(
        'POST',
        'assistant/conversations/c1/messages',
        (_) => FakeResponse.problem(403, 'ai_not_enabled'),
      );

      await openNewChat(tester);
      await ask(tester, question);
      await tapAndSettle(tester, find.text('Turn on the assistant'));

      expect(find.text('Sent to the AI provider'), findsOneWidget);
    });

    testWidgets('provider down: the saved question stays in the chat', (
      tester,
    ) async {
      final backend = await openAssistant(tester);
      backend
        ..on(
          'POST',
          'assistant/conversations/c1/messages',
          (_) => FakeResponse.problem(503, 'provider_unavailable'),
        )
        ..reply('GET', 'assistant/conversations/c1', 200, {
          ...conversationJson(title: question),
          'messages': [
            chatMessageJson(id: 'q1', role: 'user', content: question),
          ],
        });

      await openNewChat(tester);
      await ask(tester, question);

      expect(
        find.text(
          "The assistant can't answer right now. Your question is saved; "
          'please try again later.',
        ),
        findsOneWidget,
      );
      expect(find.text(question), findsWidgets);
      final field = tester.widget<TextField>(find.byType(TextField));
      expect(field.controller!.text, isEmpty);
      expect(field.enabled, isTrue);
    });

    testWidgets('offline: the question goes back in the box', (tester) async {
      final backend = await openAssistant(tester);

      await openNewChat(tester);
      backend.offline = true;
      await ask(tester, question);

      expect(find.textContaining("Can't reach SpendScope"), findsOneWidget);
      final field = tester.widget<TextField>(find.byType(TextField));
      expect(field.controller!.text, question);
      expect(field.enabled, isTrue);
    });
  });

  for (final brightness in Brightness.values) {
    testWidgets('consent screen accessible in the ${brightness.name} theme', (
      tester,
    ) async {
      final semantics = tester.ensureSemantics();
      await openAssistant(
        tester,
        consent: aiConsentJson(),
        brightness: brightness,
      );
      await expectAccessible(tester);
      await tapAndSettle(tester, find.text('Set up the assistant'));
      await expectAccessible(tester);
      semantics.dispose();
    });

    testWidgets('chat accessible in the ${brightness.name} theme', (
      tester,
    ) async {
      final semantics = tester.ensureSemantics();
      await openAssistant(
        tester,
        conversations: [conversationJson()],
        brightness: brightness,
      );
      await expectAccessible(tester);
      await openNewChat(tester);
      await ask(tester, question);
      await expectAccessible(tester);
      semantics.dispose();
    });
  }

  group('describeSource', () {
    AnswerSource source(String tool, [Map<String, dynamic>? arguments]) =>
        AnswerSource(tool: tool, arguments: arguments ?? {});

    test('names each tool with its period or month', () {
      const period = {'start_date': '2026-11-01', 'end_date': '2026-11-30'};
      expect(
        describeSource(source('get_spending_summary', period)),
        'Income and spending, 1 Nov 2026 – 30 Nov 2026',
      );
      expect(
        describeSource(source('get_budget_status', {'month': '2026-11'})),
        'Budgets, November 2026',
      );
      expect(describeSource(source('get_goal_progress')), 'Savings goals');
      expect(
        describeSource(source('get_period_comparison', period)),
        'Comparison with the period before, 1 Nov 2026 – 30 Nov 2026',
      );
    });

    test('leaves out arguments it cannot read', () {
      expect(
        describeSource(
          source('get_category_breakdown', {'start_date': 'soon'}),
        ),
        'Spending by category',
      );
      expect(
        describeSource(source('get_budget_status', {'month': '2026-13'})),
        'Budgets',
      );
      expect(describeSource(source('something_new')), 'something_new');
    });
  });

  group('chatbox', () {
    const starters = [
      'How much did I spend last month?',
      'Which category did I spend the most on this month?',
      'Am I within my budgets this month?',
      'How are my savings goals doing?',
    ];
    Finder card(String text) =>
        find.ancestor(of: find.text(text), matching: find.byType(Card));

    testWidgets('starter cards: two per row when wide, one on a phone', (
      tester,
    ) async {
      await openAssistant(tester, size: desktopSize);
      await openNewChat(tester);

      for (final text in starters) {
        expect(card(text), findsOneWidget);
      }
      final first = tester.getRect(card(starters[0]));
      final second = tester.getRect(card(starters[1]));
      expect(second.top, first.top); // side by side
      expect(second.left, greaterThan(first.right));
    });

    testWidgets('starter cards stack in one column on a narrow window', (
      tester,
    ) async {
      await openAssistant(tester, size: smallPhoneSize);
      await openNewChat(tester);

      final first = tester.getRect(card(starters[0]));
      final second = tester.getRect(card(starters[1]));
      expect(second.left, first.left);
      expect(second.top, greaterThan(first.bottom));
      expect(tester.takeException(), isNull);
    });

    testWidgets('a starter card asks its question in one tap', (tester) async {
      final backend = await openAssistant(tester);
      await openNewChat(tester);

      await tapAndSettle(tester, card(starters[2]));

      expect(backend.lastBody('POST', 'assistant/conversations/c1/messages'), {
        'content': starters[2],
      });
    });

    testWidgets('starter cards do nothing once the day is used up', (
      tester,
    ) async {
      final backend = await openAssistant(tester, asked: 30);
      await openNewChat(tester);

      await tapAndSettle(tester, card(starters[2]));

      expect(
        backend.requestsTo('POST', 'assistant/conversations/c1/messages'),
        isEmpty,
      );
    });

    testWidgets('answers have the badge and Copy; questions do not', (
      tester,
    ) async {
      await openAssistant(tester, conversations: [conversationJson()]);

      await tapAndSettle(tester, find.text('How much did I spend on food?'));

      // The history holds one question and one answer.
      expect(find.byType(AssistantBadge), findsOneWidget);
      expect(find.byTooltip('Copy answer'), findsOneWidget);
      expect(find.byType(SourcePill), findsOneWidget);
      expect(
        find.descendant(
          of: find.byType(SourcePill),
          matching: find.text('Looked up: Budgets, December 2026'),
        ),
        findsOneWidget,
      );
    });

    testWidgets('Copy answer copies the answer as plain text', (tester) async {
      String? copied;
      tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        SystemChannels.platform,
        (call) async {
          if (call.method == 'Clipboard.setData') {
            copied = (call.arguments as Map)['text'] as String;
          }
          return null;
        },
      );
      addTearDown(
        () => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
          SystemChannels.platform,
          null,
        ),
      );
      final backend = await openAssistant(tester);
      backend.reply('POST', 'assistant/conversations/c1/messages', 201, {
        ...answerJson(),
        'message': chatMessageJson(
          id: 'a1',
          role: 'assistant',
          content:
              'You spent **₹2,000.00** in November 2026.\n- Food: ₹1,500.00',
        ),
      });
      await openNewChat(tester);
      await ask(tester, question);

      await tapAndSettle(tester, find.byTooltip('Copy answer'));

      // As the user reads it: no asterisks, bullets as "•".
      expect(
        copied,
        'You spent ₹2,000.00 in November 2026.\n• Food: ₹1,500.00',
      );
      expect(find.text('Answer copied'), findsOneWidget);
    });

    testWidgets('typing dots and a busy Send while the answer is on its way', (
      tester,
    ) async {
      final backend = await openAssistant(tester);
      final release = backend.hold(
        'POST',
        'assistant/conversations/c1/messages',
      );
      await openNewChat(tester);
      await tester.enterText(
        find.widgetWithText(TextField, 'Your question'),
        question,
      );
      await tester.tap(find.byTooltip('Send'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));

      expect(find.byType(TypingIndicator), findsOneWidget);
      expect(find.bySemanticsLabel(TypingIndicator.label), findsOneWidget);
      expect(find.byTooltip('Send'), findsNothing);
      expect(find.bySemanticsLabel('Sending'), findsOneWidget);
      // The dots pulse in turn.
      double dot(int index) => tester
          .widget<Opacity>(find.byKey(ValueKey('typing-dot-$index')))
          .opacity;
      final before = [dot(0), dot(1), dot(2)];
      await tester.pump(const Duration(milliseconds: 400));
      expect([dot(0), dot(1), dot(2)], isNot(before));
      expect(dot(0), isNot(dot(1)));

      release.complete();
      await tester.pumpAndSettle();

      expect(find.byType(TypingIndicator), findsNothing);
      expect(find.byTooltip('Send'), findsOneWidget);
      expect(find.text(answer), findsOneWidget);
    });

    testWidgets('the dots stand still when the system asks for less motion', (
      tester,
    ) async {
      tester.platformDispatcher.accessibilityFeaturesTestValue =
          const FakeAccessibilityFeatures(disableAnimations: true);
      addTearDown(
        tester.platformDispatcher.clearAccessibilityFeaturesTestValue,
      );
      final backend = await openAssistant(tester);
      final release = backend.hold(
        'POST',
        'assistant/conversations/c1/messages',
      );
      await openNewChat(tester);
      await tester.enterText(
        find.widgetWithText(TextField, 'Your question'),
        question,
      );
      await tester.tap(find.byTooltip('Send'));
      await tester.pump();

      double dot() => tester
          .widget<Opacity>(find.byKey(const ValueKey('typing-dot-1')))
          .opacity;
      final still = dot();
      await tester.pump(const Duration(milliseconds: 500));
      expect(dot(), still);

      release.complete();
      await tester.pumpAndSettle();
    });

    testWidgets('the question box grows to four lines, then scrolls', (
      tester,
    ) async {
      await openAssistant(tester);
      await openNewChat(tester);
      final field = find.widgetWithText(TextField, 'Your question');
      final oneLine = tester.getSize(field).height;

      await tester.enterText(field, 'a\nb\nc');
      await tester.pump();
      final threeLines = tester.getSize(field).height;
      await tester.enterText(field, 'a\nb\nc\nd\ne\nf\ng');
      await tester.pump();
      final many = tester.getSize(field).height;

      expect(threeLines, greaterThan(oneLine));
      expect(many, greaterThan(threeLines));
      expect(tester.widget<TextField>(field).maxLines, 4);
      await tester.enterText(field, 'a\nb\nc\nd\ne\nf\ng\nh\ni');
      await tester.pump();
      expect(tester.getSize(field).height, many); // capped at four lines
    });
  });
}
