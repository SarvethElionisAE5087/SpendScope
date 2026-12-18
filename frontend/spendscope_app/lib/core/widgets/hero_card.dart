import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/theme/app_colors.dart';
import 'package:spendscope_app/core/theme/app_spacing.dart';

/// The card for a screen's main figure, such as this month on Home (app UI
/// revamp): a deep emerald gradient with a soft shadow, in light and dark.
///
/// Text and icons inside take [foregroundOf], which keeps them above 4.5:1
/// on every part of the gradient.
class HeroCard extends StatelessWidget {
  const HeroCard({super.key, required this.child});

  final Widget child;

  /// The text and icon colour on the card.
  static Color foregroundOf(BuildContext context) =>
      Theme.of(context).brightness == Brightness.light
      ? Colors.white
      : AppColors.emerald100;

  /// The gradient's colours, start to end.
  static List<Color> coloursOf(BuildContext context) =>
      Theme.of(context).brightness == Brightness.light
      ? const [AppColors.emerald700, AppColors.emerald900]
      : const [AppColors.emerald900, AppColors.navy700];

  @override
  Widget build(BuildContext context) {
    final foreground = foregroundOf(context);
    return DecoratedBox(
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(AppRadius.lg),
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: coloursOf(context),
        ),
        boxShadow: [
          BoxShadow(
            color: AppColors.emerald900.withValues(alpha: 0.18),
            blurRadius: 24,
            offset: const Offset(0, 8),
          ),
        ],
      ),
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.xl),
        child: IconTheme.merge(
          data: IconThemeData(color: foreground),
          child: DefaultTextStyle.merge(
            style: TextStyle(color: foreground),
            child: child,
          ),
        ),
      ),
    );
  }
}
