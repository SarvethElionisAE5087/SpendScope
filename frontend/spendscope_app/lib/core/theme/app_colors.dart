import 'package:material_ui/material_ui.dart';

/// SpendScope brand palette: deep navy, emerald accent and soft greys.
///
/// Screens should normally use `Theme.of(context).colorScheme`. Use these
/// constants directly only for brand artwork that looks the same in light and
/// dark themes, such as the logo and illustrations.
abstract final class AppColors {
  // Warnings, such as a budget near its limit (app UI revamp). Amber 700 stays
  // above 4.5:1 on light cards; amber 300 on dark ones.
  static const Color amber300 = Color(0xFFFCD34D);
  static const Color amber700 = Color(0xFFB45309);

  static const Color navy950 = Color(0xFF050D1C);
  static const Color navy900 = Color(0xFF071226);
  static const Color navy800 = Color(0xFF0B1B36);
  static const Color navy700 = Color(0xFF102544);
  static const Color navy600 = Color(0xFF173158);
  static const Color navy500 = Color(0xFF22406E);
  static const Color navy100 = Color(0xFFE3E9F3);

  static const Color emerald100 = Color(0xFFD1FAE5);
  static const Color emerald300 = Color(0xFF6EE7B7);
  static const Color emerald400 = Color(0xFF34D399);
  static const Color emerald500 = Color(0xFF10B981);
  static const Color emerald700 = Color(0xFF047857);
  static const Color emerald900 = Color(0xFF064E3B);

  static const Color grey50 = Color(0xFFF6F8FB);
  static const Color grey100 = Color(0xFFEDF1F6);
  static const Color grey200 = Color(0xFFE2E8F0);
  static const Color grey300 = Color(0xFFCBD5E1);
  static const Color grey400 = Color(0xFF94A3B8);
  static const Color grey600 = Color(0xFF475569);

  // Secondary chart colours for illustrations.
  static const Color teal400 = Color(0xFF2DD4BF);
  static const Color sky400 = Color(0xFF60A5FA);
}
