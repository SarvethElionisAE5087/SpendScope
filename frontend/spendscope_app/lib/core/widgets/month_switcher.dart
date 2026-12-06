import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/formatting/months.dart';

/// "‹ December 2026 ›": moves between calendar months ("2026-12").
class MonthSwitcher extends StatelessWidget {
  const MonthSwitcher({
    super.key,
    required this.month,
    required this.onChanged,
  });

  final String month;
  final ValueChanged<String> onChanged;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        IconButton(
          tooltip: 'Previous month',
          icon: const Icon(Icons.chevron_left),
          onPressed: () => onChanged(Months.add(month, -1)),
        ),
        // Flexible: with large text the month wraps instead of overflowing.
        Flexible(
          child: Semantics(
            liveRegion: true,
            child: Text(
              Months.label(month),
              textAlign: TextAlign.center,
              style: Theme.of(context).textTheme.titleMedium,
            ),
          ),
        ),
        IconButton(
          tooltip: 'Next month',
          icon: const Icon(Icons.chevron_right),
          onPressed: () => onChanged(Months.add(month, 1)),
        ),
      ],
    );
  }
}
