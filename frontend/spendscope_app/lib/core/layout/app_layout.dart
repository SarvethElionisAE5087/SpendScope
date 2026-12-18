/// Breakpoints and maximum widths shared by screens.
///
/// Layout is chosen from the available width, not the platform, so a narrow
/// Windows window gets the same layout as a phone (docs/ARCHITECTURE.md §3.3).
/// The breakpoints follow the Material 3 window size classes.
abstract final class AppLayout {
  /// Windows narrower than this are "compact" (phones in portrait).
  static const double compactMaxWidth = 600;

  /// Windows at least this wide are "expanded" (desktop windows, tablets in
  /// landscape) and can use side-by-side layouts.
  static const double expandedMinWidth = 840;

  /// Maximum width of a single-column layout, so it is not stretched on wide
  /// windows.
  static const double singleColumnMaxWidth = 560;

  /// Maximum width of a side-by-side layout.
  static const double wideMaxWidth = 1120;

  /// Maximum width of a centred panel such as a card.
  static const double panelMaxWidth = 480;

  /// Maximum width of a screen's content on a wide window (app UI revamp), so
  /// cards are not stretched across a whole monitor.
  static const double contentMaxWidth = 1100;

  /// From this content width, cards sit in two columns.
  static const double twoColumnMinWidth = 800;

  /// Maximum width of a long list of rows, such as transactions, which reads
  /// best in one column.
  static const double listMaxWidth = 800;

  static double horizontalPadding(double windowWidth) =>
      windowWidth < compactMaxWidth ? 24 : 40;
}
