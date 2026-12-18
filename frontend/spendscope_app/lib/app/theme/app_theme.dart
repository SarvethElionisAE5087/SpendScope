import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/theme/app_colors.dart';
import 'package:spendscope_app/core/theme/app_spacing.dart';

/// Material 3 light and dark themes built from the SpendScope palette.
///
/// Text is set in Inter, bundled in assets/fonts so no font is fetched over
/// the network, with tabular figures everywhere so amounts line up in lists,
/// totals and charts.
abstract final class AppTheme {
  static const String fontFamily = 'Inter';

  static final ThemeData light = _build(
    ColorScheme.fromSeed(
      seedColor: AppColors.emerald500,
      // Emerald 700 keeps white button text above 4.5:1 contrast.
      primary: AppColors.emerald700,
      onPrimary: Colors.white,
      primaryContainer: AppColors.emerald100,
      onPrimaryContainer: AppColors.emerald900,
      secondary: AppColors.navy700,
      onSecondary: Colors.white,
      // Set explicitly: tonal buttons use these, and the seed would otherwise
      // generate an off-brand sage green.
      secondaryContainer: AppColors.navy100,
      onSecondaryContainer: AppColors.navy800,
      surface: AppColors.grey50,
      onSurface: AppColors.navy800,
      onSurfaceVariant: AppColors.grey600,
      surfaceContainerLowest: Colors.white,
      surfaceContainerLow: AppColors.grey100,
      outline: AppColors.grey400,
      outlineVariant: AppColors.grey200,
    ),
  );

  static final ThemeData dark = _build(
    ColorScheme.fromSeed(
      seedColor: AppColors.emerald500,
      brightness: Brightness.dark,
      primary: AppColors.emerald400,
      onPrimary: AppColors.navy900,
      primaryContainer: AppColors.emerald900,
      onPrimaryContainer: AppColors.emerald100,
      secondary: const Color(0xFF9DB7E0),
      onSecondary: AppColors.navy900,
      secondaryContainer: AppColors.navy600,
      onSecondaryContainer: AppColors.navy100,
      surface: AppColors.navy900,
      onSurface: const Color(0xFFF1F5F9),
      onSurfaceVariant: const Color(0xFFA9B6CA),
      surfaceContainerLowest: AppColors.navy950,
      surfaceContainerLow: AppColors.navy800,
      surfaceContainer: AppColors.navy700,
      surfaceContainerHigh: AppColors.navy600,
      surfaceContainerHighest: AppColors.navy500,
      outline: const Color(0xFF5B6E8C),
      outlineVariant: const Color(0xFF1F365A),
    ),
  );

  static ThemeData _build(ColorScheme scheme) {
    final base = ThemeData(colorScheme: scheme, fontFamily: fontFamily);
    final light = scheme.brightness == Brightness.light;
    final text = base.textTheme;
    final textTheme = _tabular(
      text.copyWith(
        displaySmall: text.displaySmall?.copyWith(
          fontWeight: FontWeight.w700,
          letterSpacing: -0.5,
        ),
        headlineMedium: text.headlineMedium?.copyWith(
          fontWeight: FontWeight.w700,
          letterSpacing: -0.25,
        ),
        titleLarge: text.titleLarge?.copyWith(fontWeight: FontWeight.w600),
        titleMedium: text.titleMedium?.copyWith(fontWeight: FontWeight.w600),
        labelLarge: text.labelLarge?.copyWith(fontWeight: FontWeight.w600),
      ),
    );

    const buttonShape = RoundedRectangleBorder(
      borderRadius: BorderRadius.all(Radius.circular(16)),
    );
    const buttonMinimumSize = Size(64, 52);
    const buttonPadding = EdgeInsets.symmetric(horizontal: 24);
    final buttonTextStyle = textTheme.labelLarge?.copyWith(fontSize: 16);

    const fieldShape = BorderRadius.vertical(
      top: Radius.circular(AppRadius.sm),
    );
    final selectedLabel = textTheme.labelMedium?.copyWith(
      fontWeight: FontWeight.w600,
      color: scheme.onSurface,
    );
    final otherLabel = textTheme.labelMedium?.copyWith(
      color: scheme.onSurfaceVariant,
    );

    return base.copyWith(
      textTheme: textTheme,
      primaryTextTheme: _tabular(base.primaryTextTheme),
      scaffoldBackgroundColor: scheme.surface,
      // Filled fields with a rounded top and a clear line: the line keeps the
      // field's edge visible (it is onSurfaceVariant, well above 3:1), and it
      // turns into a thick primary line on focus.
      inputDecorationTheme: InputDecorationThemeData(
        filled: true,
        fillColor: scheme.surfaceContainerLow,
        border: const UnderlineInputBorder(borderRadius: fieldShape),
        enabledBorder: UnderlineInputBorder(
          borderRadius: fieldShape,
          borderSide: BorderSide(color: scheme.onSurfaceVariant),
        ),
        focusedBorder: UnderlineInputBorder(
          borderRadius: fieldShape,
          borderSide: BorderSide(color: scheme.primary, width: 2),
        ),
        errorBorder: UnderlineInputBorder(
          borderRadius: fieldShape,
          borderSide: BorderSide(color: scheme.error),
        ),
        focusedErrorBorder: UnderlineInputBorder(
          borderRadius: fieldShape,
          borderSide: BorderSide(color: scheme.error, width: 2),
        ),
      ),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: light
            ? scheme.surfaceContainerLowest
            : scheme.surfaceContainerLow,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
        indicatorColor: scheme.primaryContainer,
        labelTextStyle: WidgetStateProperty.resolveWith(
          (states) => states.contains(WidgetState.selected)
              ? selectedLabel
              : otherLabel,
        ),
      ),
      navigationRailTheme: NavigationRailThemeData(
        backgroundColor: scheme.surface,
        indicatorColor: scheme.primaryContainer,
        selectedLabelTextStyle: selectedLabel,
        unselectedLabelTextStyle: otherLabel,
      ),
      chipTheme: const ChipThemeData(
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.all(Radius.circular(AppRadius.sm)),
        ),
      ),
      listTileTheme: const ListTileThemeData(
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.all(Radius.circular(AppRadius.md)),
        ),
      ),
      floatingActionButtonTheme: FloatingActionButtonThemeData(
        backgroundColor: scheme.primary,
        foregroundColor: scheme.onPrimary,
        elevation: 2,
        highlightElevation: 4,
        shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.all(Radius.circular(18)),
        ),
      ),
      segmentedButtonTheme: SegmentedButtonThemeData(
        style: SegmentedButton.styleFrom(
          shape: const RoundedRectangleBorder(
            borderRadius: BorderRadius.all(Radius.circular(AppRadius.sm)),
          ),
        ),
      ),
      progressIndicatorTheme: ProgressIndicatorThemeData(
        linearTrackColor: scheme.surfaceContainerHighest,
        linearMinHeight: 6,
        borderRadius: const BorderRadius.all(Radius.circular(3)),
      ),
      pageTransitionsTheme: const PageTransitionsTheme(
        builders: {
          TargetPlatform.android: FadeForwardsPageTransitionsBuilder(),
          TargetPlatform.windows: FadeForwardsPageTransitionsBuilder(),
        },
      ),
      appBarTheme: AppBarThemeData(
        backgroundColor: scheme.surface,
        foregroundColor: scheme.onSurface,
        elevation: 0,
        scrolledUnderElevation: 0,
        surfaceTintColor: Colors.transparent,
        centerTitle: false,
        titleTextStyle: textTheme.titleLarge?.copyWith(color: scheme.onSurface),
      ),
      // Dialogs on the same surface as cards. Material's default dialog colour
      // in the light theme left green text buttons at 4.49:1, below the 4.5:1
      // contrast minimum (found by the T-408 accessibility pass).
      dialogTheme: DialogThemeData(
        backgroundColor: scheme.brightness == Brightness.light
            ? scheme.surfaceContainerLowest
            : scheme.surfaceContainerHigh,
      ),
      // Bordered cards that sit slightly above the page.
      cardTheme: CardThemeData(
        elevation: 1,
        shadowColor: Colors.black.withValues(alpha: light ? 0.06 : 0.3),
        surfaceTintColor: Colors.transparent,
        margin: EdgeInsets.zero,
        color: scheme.brightness == Brightness.light
            ? scheme.surfaceContainerLowest
            : scheme.surfaceContainerLow,
        shape: RoundedRectangleBorder(
          borderRadius: const BorderRadius.all(Radius.circular(24)),
          side: BorderSide(color: scheme.outlineVariant),
        ),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          minimumSize: buttonMinimumSize,
          padding: buttonPadding,
          shape: buttonShape,
          textStyle: buttonTextStyle,
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          minimumSize: buttonMinimumSize,
          padding: buttonPadding,
          shape: buttonShape,
          textStyle: buttonTextStyle,
          foregroundColor: scheme.onSurface,
          side: BorderSide(color: scheme.outline),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          shape: const RoundedRectangleBorder(
            borderRadius: BorderRadius.all(Radius.circular(12)),
          ),
        ),
      ),
      dividerTheme: DividerThemeData(
        color: scheme.outlineVariant,
        thickness: 1,
        space: 1,
      ),
    );
  }

  /// Every style with tabular figures: digits all take the same width, so
  /// amounts line up in columns and do not jiggle as they change.
  static TextTheme _tabular(TextTheme theme) {
    TextStyle? tab(TextStyle? style) =>
        style?.copyWith(fontFeatures: const [FontFeature.tabularFigures()]);
    return TextTheme(
      displayLarge: tab(theme.displayLarge),
      displayMedium: tab(theme.displayMedium),
      displaySmall: tab(theme.displaySmall),
      headlineLarge: tab(theme.headlineLarge),
      headlineMedium: tab(theme.headlineMedium),
      headlineSmall: tab(theme.headlineSmall),
      titleLarge: tab(theme.titleLarge),
      titleMedium: tab(theme.titleMedium),
      titleSmall: tab(theme.titleSmall),
      bodyLarge: tab(theme.bodyLarge),
      bodyMedium: tab(theme.bodyMedium),
      bodySmall: tab(theme.bodySmall),
      labelLarge: tab(theme.labelLarge),
      labelMedium: tab(theme.labelMedium),
      labelSmall: tab(theme.labelSmall),
    );
  }
}
