import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/app.dart';

/// Window sizes in logical pixels for responsive layout checks.
const Size phoneSize = Size(390, 844);
const Size smallPhoneSize = Size(320, 568);
const Size desktopSize = Size(1440, 900);

/// Starts the full app (router, themes, providers) in a window of [size].
Future<void> pumpSpendScopeApp(
  WidgetTester tester, {
  Size size = phoneSize,
  double textScale = 1.0,
  Brightness platformBrightness = Brightness.light,
}) async {
  tester.view
    ..physicalSize = size
    ..devicePixelRatio = 1.0;
  tester.platformDispatcher
    ..textScaleFactorTestValue = textScale
    ..platformBrightnessTestValue = platformBrightness;
  addTearDown(tester.view.reset);
  addTearDown(tester.platformDispatcher.clearAllTestValues);

  await tester.pumpWidget(const ProviderScope(child: SpendScopeApp()));
  await tester.pumpAndSettle();
}

/// Scrolls [finder] into view, taps it and waits for animations to finish.
Future<void> tapAndSettle(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}
