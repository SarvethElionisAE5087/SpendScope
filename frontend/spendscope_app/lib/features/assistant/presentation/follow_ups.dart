import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/core/formatting/months.dart';
import 'package:spendscope_app/features/assistant/data/assistant_api.dart';

/// At most this many follow-up questions under an answer.
const int maxFollowUps = 3;

/// Follow-up questions offered under the latest answer (T-524), chosen from
/// what the answer looked up.
///
/// They are fixed texts with a period or month filled in, never words of the
/// model or of the user's records, so nothing injected can become a question
/// the user is invited to send. None after a draft: its card has the next step.
List<String> followUpsFor(ChatMessage answer) {
  if (answer.fromUser || answer.drafts.isNotEmpty) {
    return const [];
  }
  final questions = <String>[
    for (final source in answer.sources) ..._after(source),
    if (answer.sources.isEmpty) ..._starters,
  ];
  return questions.toSet().take(maxFollowUps).toList();
}

const String _budgets = 'Am I within my budgets this month?';
const String _goals = 'How are my savings goals doing?';
const String _thisMonth = 'How much did I spend this month?';
const List<String> _starters = [_thisMonth, _goals];

List<String> _after(AnswerSource source) {
  final period = _Period.of(source.arguments);
  final month = _month(source.arguments['month']);
  return switch (source.tool) {
    'get_spending_summary' when period != null => [
      period.compare,
      period.byCategory,
    ],
    'get_category_breakdown' when period != null => [period.compare, _budgets],
    'get_period_comparison' when period != null => [
      period.byCategory,
      _budgets,
    ],
    'get_budget_status' when month != null => [
      'Which categories did I spend the most on in ${Months.label(month)}?',
      'How does ${Months.label(month)} compare with '
          '${Months.label(Months.add(month, -1))}?',
    ],
    'get_goal_progress' => [_thisMonth, _budgets],
    _ => const [],
  };
}

String? _month(Object? value) =>
    value is String && RegExp(r'^\d{4}-(0[1-9]|1[0-2])$').hasMatch(value)
    ? value
    : null;

/// A period a tool looked at, named as the chat names it.
class _Period {
  const _Period(this.label, this.previousMonth);

  static _Period? of(Map<String, dynamic> arguments) {
    final start = arguments['start_date'];
    final end = arguments['end_date'];
    if (start is! String || end is! String) {
      return null;
    }
    final DateTime from;
    final DateTime to;
    try {
      from = Dates.fromApi(start);
      to = Dates.fromApi(end);
    } on FormatException {
      return null;
    }
    final month = Months.key(from);
    final wholeMonth =
        from.day == 1 && to == DateTime(from.year, from.month + 1, 0);
    return wholeMonth
        ? _Period(Months.label(month), Months.label(Months.add(month, -1)))
        : _Period('${Dates.short(from)} – ${Dates.short(to)}', null);
  }

  final String label;

  /// The month before, when the period is one whole month.
  final String? previousMonth;

  String get compare => previousMonth == null
      ? 'How does $label compare with the period before?'
      : 'How does $label compare with $previousMonth?';

  String get byCategory =>
      'Which categories did I spend the most on in $label?';
}
