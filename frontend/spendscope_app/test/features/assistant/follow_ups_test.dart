// Which follow-up questions an answer offers (T-524).
import 'package:flutter_test/flutter_test.dart';

import 'package:spendscope_app/features/assistant/data/assistant_api.dart';
import 'package:spendscope_app/features/assistant/presentation/follow_ups.dart';

import '../../helpers/fixtures.dart';

const Map<String, String> november = {
  'start_date': '2026-11-01',
  'end_date': '2026-11-30',
};

ChatMessage answerAfter(
  List<Map<String, dynamic>> sources, {
  List<Map<String, dynamic>> drafts = const [],
  String role = 'assistant',
}) => ChatMessage.fromJson(
  chatMessageJson(
    id: 'a1',
    role: role,
    content: 'An answer.',
    sources: sources,
    drafts: drafts,
  ),
);

Map<String, dynamic> source(String tool, [Map<String, String>? arguments]) => {
  'tool': tool,
  'arguments': arguments ?? const <String, String>{},
};

void main() {
  test('after a month\'s summary: compare it, and break it down', () {
    expect(
      followUpsFor(answerAfter([source('get_spending_summary', november)])),
      [
        'How does November 2026 compare with October 2026?',
        'Which categories did I spend the most on in November 2026?',
      ],
    );
  });

  test('a part of a month is compared with the period before', () {
    final answer = answerAfter([
      source('get_category_breakdown', {
        'start_date': '2026-12-01',
        'end_date': '2026-12-13',
      }),
    ]);

    expect(followUpsFor(answer), [
      'How does 1 Dec 2026 – 13 Dec 2026 compare with the period before?',
      'Am I within my budgets this month?',
    ]);
  });

  test('after a comparison, budgets and goals', () {
    expect(
      followUpsFor(answerAfter([source('get_period_comparison', november)])),
      [
        'Which categories did I spend the most on in November 2026?',
        'Am I within my budgets this month?',
      ],
    );
    expect(
      followUpsFor(
        answerAfter([
          source('get_budget_status', {'month': '2026-01'}),
        ]),
      ),
      [
        'Which categories did I spend the most on in January 2026?',
        'How does January 2026 compare with December 2025?',
      ],
    );
    expect(followUpsFor(answerAfter([source('get_goal_progress')])), [
      'How much did I spend this month?',
      'Am I within my budgets this month?',
    ]);
  });

  test('several look-ups give at most three questions, each once', () {
    final questions = followUpsFor(
      answerAfter([
        source('get_category_breakdown', november),
        source('get_goal_progress'),
        source('get_spending_summary', november),
      ]),
    );

    expect(questions, hasLength(maxFollowUps));
    expect(questions.toSet(), hasLength(maxFollowUps));
  });

  test('an answer that looked nothing up offers starting questions', () {
    expect(followUpsFor(answerAfter(const [])), [
      'How much did I spend this month?',
      'How are my savings goals doing?',
    ]);
  });

  test('none after a draft, under a question, or for unreadable arguments', () {
    expect(
      followUpsFor(
        answerAfter(const [], drafts: [draftJson(occurredOn: '2026-12-13')]),
      ),
      isEmpty,
    );
    expect(followUpsFor(answerAfter(const [], role: 'user')), isEmpty);
    expect(
      followUpsFor(
        answerAfter([
          source('get_spending_summary', {'start_date': 'last month'}),
          source('get_budget_status', {'month': 'November'}),
          source('some_new_tool'),
        ]),
      ),
      isEmpty,
    );
  });
}
