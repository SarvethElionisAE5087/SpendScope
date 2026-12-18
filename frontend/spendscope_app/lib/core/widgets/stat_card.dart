import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/theme/app_spacing.dart';

/// One figure in a card, such as this month's income (app UI revamp): an icon
/// badge, a label, the amount large, and optionally how it changed.
///
/// [compact] is for screens whose figures sit above a list, such as the totals
/// on Transactions: the icon is small beside the label and the amount smaller,
/// so the list starts higher.
class StatCard extends StatelessWidget {
  const StatCard({
    super.key,
    required this.label,
    required this.amount,
    required this.icon,
    this.trend,
    this.compact = false,
  });

  final String label;
  final String amount;
  final IconData icon;
  final TrendBadge? trend;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final labelStyle = theme.textTheme.labelLarge?.copyWith(
      color: scheme.onSurfaceVariant,
    );
    final header = compact
        ? Row(
            children: [
              ExcludeSemantics(
                child: Icon(icon, size: 18, color: scheme.onSurfaceVariant),
              ),
              const SizedBox(width: 6),
              Expanded(child: Text(label, style: labelStyle)),
            ],
          )
        : Row(
            children: [
              ExcludeSemantics(
                child: SizedBox.square(
                  dimension: 32,
                  child: DecoratedBox(
                    decoration: BoxDecoration(
                      color: scheme.secondaryContainer,
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: Icon(
                      icon,
                      size: 18,
                      color: scheme.onSecondaryContainer,
                    ),
                  ),
                ),
              ),
              const SizedBox(width: AppSpacing.sm),
              Expanded(child: Text(label, style: labelStyle)),
            ],
          );
    return Card(
      child: Padding(
        padding: EdgeInsets.all(compact ? AppSpacing.md : AppSpacing.lg),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            header,
            SizedBox(height: compact ? AppSpacing.xs : AppSpacing.md),
            // Large, but never wider than the card: big amounts shrink.
            FittedBox(
              fit: BoxFit.scaleDown,
              alignment: AlignmentDirectional.centerStart,
              child: Text(
                amount,
                style:
                    (compact
                            ? theme.textTheme.titleLarge
                            : theme.textTheme.headlineSmall)
                        ?.copyWith(fontWeight: FontWeight.w700),
              ),
            ),
            if (trend != null) ...[
              const SizedBox(height: AppSpacing.sm),
              trend!,
            ],
          ],
        ),
      ),
    );
  }
}

/// How a figure changed since an earlier period, as words and a colour, so
/// colour is never the only signal: "▲ 12% vs Oct". Green when the change is
/// good (income up, spending down), red when it is not.
class TrendBadge extends StatelessWidget {
  const TrendBadge({
    super.key,
    required this.percent,
    required this.goodWhenUp,
    required this.comparedWith,
    required this.comparedWithInFull,
  });

  /// The change in percent, such as 12.4 or -8.
  final double percent;

  /// True for income, false for spending.
  final bool goodWhenUp;

  /// The earlier period, short ("Oct") and in full ("October 2026").
  final String comparedWith;
  final String comparedWithInFull;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final rounded = percent.abs().round();
    final flat = rounded == 0;
    final up = percent > 0;
    final good = !flat && up == goodWhenUp;
    final (background, foreground) = flat
        ? (scheme.surfaceContainerHighest, scheme.onSurfaceVariant)
        : good
        ? (scheme.primaryContainer, scheme.onPrimaryContainer)
        : (scheme.errorContainer, scheme.onErrorContainer);
    final text = flat
        ? 'Same as $comparedWith'
        : '${up ? '▲' : '▼'} $rounded% vs $comparedWith';
    final spoken = flat
        ? 'About the same as $comparedWithInFull'
        : '${up ? 'Up' : 'Down'} $rounded percent on $comparedWithInFull';
    return Semantics(
      label: spoken,
      excludeSemantics: true,
      child: DecoratedBox(
        decoration: BoxDecoration(
          color: background,
          borderRadius: BorderRadius.circular(AppRadius.sm),
        ),
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
          child: Text(
            text,
            style: theme.textTheme.labelMedium?.copyWith(
              color: foreground,
              fontWeight: FontWeight.w600,
            ),
          ),
        ),
      ),
    );
  }
}
