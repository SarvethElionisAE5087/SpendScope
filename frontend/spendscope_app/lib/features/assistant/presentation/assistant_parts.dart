import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/core/formatting/months.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/features/assistant/data/assistant_api.dart';

/// Error codes of the assistant endpoints (docs/API_DOCUMENTATION.md §3.13).
abstract final class AssistantErrors {
  static const String notEnabled = 'ai_not_enabled';
  static const String dailyLimit = 'ai_daily_limit_reached';
  static const String unavailableToday = 'ai_unavailable_today';
  static const String providerUnavailable = 'provider_unavailable';
  static const String notFound = 'not_found';

  /// A message for [error] that says what happened and what to do. The
  /// generic messages for 429 and 503 ("Too many attempts", "having
  /// trouble") would mislead here.
  static String message(ApiException error, {int? dailyLimit}) =>
      switch (error.code) {
        notEnabled => 'The AI assistant is off. Turn it on to ask questions.',
        AssistantErrors.dailyLimit =>
          'You have asked ${dailyLimit ?? 'all your'} questions today, the '
              'daily limit. The assistant is available again tomorrow.',
        unavailableToday =>
          'The assistant has reached its limit for today. Please try again '
              'tomorrow.',
        providerUnavailable =>
          "The assistant can't answer right now. Your question is saved; "
              'please try again later.',
        notFound => 'This chat no longer exists.',
        _ => error.message,
      };
}

/// "12 of 30 questions left today", with a bar that empties as they are used.
class QuotaIndicator extends StatelessWidget {
  const QuotaIndicator({super.key, required this.usage});

  final AssistantUsage usage;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final left = usage.left;
    final label = left == 0
        ? 'No questions left today'
        : '$left of ${usage.dailyLimit} questions left today';
    return Semantics(
      label: label,
      excludeSemantics: true,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            label,
            style: theme.textTheme.bodySmall?.copyWith(
              color: left == 0
                  ? theme.colorScheme.error
                  : theme.colorScheme.onSurfaceVariant,
            ),
          ),
          const SizedBox(height: 4),
          LinearProgressIndicator(
            value: usage.dailyLimit == 0 ? 0 : left / usage.dailyLimit,
            borderRadius: BorderRadius.circular(4),
          ),
        ],
      ),
    );
  }
}

/// Asks before something that cannot be undone. True when the user chose
/// [action].
Future<bool> confirmDeletion(
  BuildContext context, {
  required String title,
  required String message,
  required String action,
}) async {
  final confirmed = await showDialog<bool>(
    context: context,
    builder: (context) => AlertDialog(
      title: Text(title),
      content: Text(message),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(false),
          child: const Text('Cancel'),
        ),
        FilledButton(
          style: FilledButton.styleFrom(
            backgroundColor: Theme.of(context).colorScheme.error,
            foregroundColor: Theme.of(context).colorScheme.onError,
          ),
          onPressed: () => Navigator.of(context).pop(true),
          child: Text(action),
        ),
      ],
    ),
  );
  return confirmed ?? false;
}

/// What a look-up covered, in words: "Spending by category, 1 Nov 2026 – 30
/// Nov 2026". Unknown tools show their name.
String describeSource(AnswerSource source) {
  final arguments = source.arguments;
  String period() {
    final start = arguments['start_date'];
    final end = arguments['end_date'];
    if (start is! String || end is! String) {
      return '';
    }
    try {
      return ', ${Dates.short(Dates.fromApi(start))} – '
          '${Dates.short(Dates.fromApi(end))}';
    } on FormatException {
      return '';
    }
  }

  String month() {
    final value = arguments['month'];
    return value is String && RegExp(r'^\d{4}-(0[1-9]|1[0-2])$').hasMatch(value)
        ? ', ${Months.label(value)}'
        : '';
  }

  return switch (source.tool) {
    'get_spending_summary' => 'Income and spending${period()}',
    'get_category_breakdown' => 'Spending by category${period()}',
    'get_period_comparison' => 'Comparison with the period before${period()}',
    'get_budget_status' => 'Budgets${month()}',
    'get_goal_progress' => 'Savings goals',
    _ => source.tool,
  };
}
