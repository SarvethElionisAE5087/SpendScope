/// Spacing and corner radii shared by screens (app UI revamp), so gaps and
/// shapes stay consistent instead of being chosen screen by screen.
abstract final class AppSpacing {
  static const double xs = 4;
  static const double sm = 8;
  static const double md = 12;
  static const double lg = 16;
  static const double xl = 24;
  static const double xxl = 32;
}

abstract final class AppRadius {
  /// Chips, small buttons and badges.
  static const double sm = 12;

  /// Buttons, text fields and list rows.
  static const double md = 16;

  /// Cards.
  static const double lg = 24;
}
