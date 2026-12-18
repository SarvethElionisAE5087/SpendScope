import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/layout/app_layout.dart';
import 'package:spendscope_app/core/theme/app_spacing.dart';

/// Two columns of cards on a wide window, one column below
/// [AppLayout.twoColumnMinWidth] (app UI revamp). On one column, [left] comes
/// first, then [right].
class TwoColumns extends StatelessWidget {
  const TwoColumns({super.key, required this.left, required this.right});

  final List<Widget> left;
  final List<Widget> right;

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        if (constraints.maxWidth < AppLayout.twoColumnMinWidth) {
          return _stack([...left, ...right]);
        }
        return Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(child: _stack(left)),
            const SizedBox(width: AppSpacing.lg),
            Expanded(child: _stack(right)),
          ],
        );
      },
    );
  }

  static Widget _stack(List<Widget> children) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      for (final (index, child) in children.indexed) ...[
        if (index > 0) const SizedBox(height: AppSpacing.lg),
        child,
      ],
    ],
  );
}

/// Cards of the same kind, such as budgets, two per row on a wide window and
/// one per row below [AppLayout.twoColumnMinWidth] (app UI revamp).
class CardGrid extends StatelessWidget {
  const CardGrid({super.key, required this.children});

  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        final two = constraints.maxWidth >= AppLayout.twoColumnMinWidth;
        final width = two
            ? (constraints.maxWidth - AppSpacing.lg) / 2
            : constraints.maxWidth;
        return Wrap(
          spacing: AppSpacing.lg,
          runSpacing: AppSpacing.md,
          children: [
            for (final child in children) SizedBox(width: width, child: child),
          ],
        );
      },
    );
  }
}
