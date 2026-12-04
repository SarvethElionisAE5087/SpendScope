import 'package:material_ui/material_ui.dart';

/// How far through a budget or goal, as a bar plus words, so colour is never
/// the only signal.
class StatusProgress extends StatelessWidget {
  const StatusProgress({
    super.key,
    required this.percent,
    required this.status,
  });

  /// "81.18": may be above 100.
  final String percent;

  /// `ok`, `warning`, `exceeded` (budgets) or `active`, `achieved`, `paused`,
  /// `cancelled` (goals).
  final String status;

  static String label(String status) => switch (status) {
    'ok' => 'On track',
    'warning' => 'Near the limit',
    'exceeded' => 'Over budget',
    'achieved' => 'Achieved',
    'paused' => 'Paused',
    'cancelled' => 'Cancelled',
    _ => 'In progress',
  };

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final color = switch (status) {
      'exceeded' => scheme.error,
      'warning' => scheme.tertiary,
      'paused' || 'cancelled' => scheme.outline,
      _ => scheme.primary,
    };
    final value = ((double.tryParse(percent) ?? 0) / 100).clamp(0.0, 1.0);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        LinearProgressIndicator(
          value: value,
          color: color,
          minHeight: 8,
          borderRadius: BorderRadius.circular(4),
          semanticsLabel: '${label(status)}, $percent percent',
        ),
        const SizedBox(height: 4),
        Row(
          children: [
            Expanded(
              child: Text(
                label(status),
                style: theme.textTheme.labelMedium?.copyWith(
                  color: status == 'exceeded' ? scheme.error : null,
                ),
              ),
            ),
            Text('$percent%', style: theme.textTheme.labelMedium),
          ],
        ),
      ],
    );
  }
}
