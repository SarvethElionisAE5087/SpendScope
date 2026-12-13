import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/core/money/money.dart';
import 'package:spendscope_app/features/assistant/data/assistant_api.dart';

/// A transaction the assistant drafted, under its answer (T-522). Until the
/// user saves it, it offers "Review and save", which opens the pre-filled
/// transaction form; afterwards it says it is saved and links to it.
class DraftCard extends StatelessWidget {
  const DraftCard({
    super.key,
    required this.draft,
    required this.locale,
    required this.onReview,
    required this.onView,
  });

  final AssistantDraft draft;
  final String locale;
  final VoidCallback? onReview;
  final VoidCallback? onView;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final noun = draft.type == 'income' ? 'Income' : 'Expense';
    final details = [
      Dates.short(draft.occurredOn),
      draft.categoryName ?? 'No category',
      ?draft.merchant,
    ].join(' · ');
    return Padding(
      padding: const EdgeInsetsDirectional.only(top: 8, end: 48),
      child: Card(
        margin: EdgeInsets.zero,
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  ExcludeSemantics(
                    child: Icon(
                      draft.saved
                          ? Icons.check_circle_outline
                          : Icons.edit_note,
                      size: 20,
                      color: draft.saved
                          ? scheme.primary
                          : scheme.onSurfaceVariant,
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      draft.saved
                          ? '$noun saved'
                          : '$noun draft, not saved yet',
                      style: theme.textTheme.titleSmall,
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Text(
                Money.fromApi(
                  draft.amount,
                  draft.currency,
                ).format(locale: locale),
                style: theme.textTheme.titleLarge,
              ),
              Text(details),
              if (!draft.saved) ...[
                const SizedBox(height: 12),
                FilledButton.icon(
                  onPressed: onReview,
                  icon: const Icon(Icons.fact_check_outlined),
                  label: const Text('Review and save'),
                ),
              ] else if (draft.transactionId != null) ...[
                const SizedBox(height: 12),
                OutlinedButton(
                  onPressed: onView,
                  child: const Text('View transaction'),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
