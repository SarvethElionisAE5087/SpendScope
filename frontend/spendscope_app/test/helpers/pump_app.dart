import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/app.dart';
import 'package:spendscope_app/core/network/api_client.dart';
import 'package:spendscope_app/core/storage/token_store.dart';
import 'package:spendscope_app/features/receipts/data/shared_images.dart';

import 'fake_backend.dart';

/// Window sizes in logical pixels for responsive layout checks.
const Size phoneSize = Size(390, 844);
const Size smallPhoneSize = Size(320, 568);
const Size desktopSize = Size(1440, 900);

/// Starts the full app (router, themes, providers) in a window of [size].
///
/// The app talks to [backend] instead of the network and keeps tokens in
/// [tokenStore] instead of secure storage. By default there is no saved
/// session, so the app opens on the welcome screen.
Future<void> pumpSpendScopeApp(
  WidgetTester tester, {
  Size size = phoneSize,
  double textScale = 1.0,
  Brightness platformBrightness = Brightness.light,
  FakeBackend? backend,
  TokenStore? tokenStore,
  SharedImageSource sharedImages = const NoSharedImages(),
  List<Override> overrides = const [],
}) async {
  tester.view
    ..physicalSize = size
    ..devicePixelRatio = 1.0;
  tester.platformDispatcher
    ..textScaleFactorTestValue = textScale
    ..platformBrightnessTestValue = platformBrightness;
  addTearDown(tester.view.reset);
  addTearDown(tester.platformDispatcher.clearAllTestValues);

  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        apiHttpAdapterProvider.overrideWithValue(backend ?? FakeBackend()),
        tokenStoreProvider.overrideWithValue(
          tokenStore ?? InMemoryTokenStore(),
        ),
        // Never the real Android share plugin in tests.
        sharedImageSourceProvider.overrideWithValue(sharedImages),
        ...overrides,
      ],
      child: const SpendScopeApp(),
    ),
  );
  await tester.pumpAndSettle();
}

/// Scrolls [finder] into view, taps it and waits for animations to finish.
Future<void> tapAndSettle(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

/// The text field labelled [label].
Finder fieldLabelled(String label) => find.widgetWithText(TextFormField, label);

/// Types [text] into the field labelled [label].
Future<void> enterField(WidgetTester tester, String label, String text) async {
  final field = fieldLabelled(label);
  await tester.ensureVisible(field);
  await tester.enterText(field, text);
  await tester.pump();
}

/// Checks tap target sizes, labels and text contrast on the current screen.
Future<void> expectAccessible(WidgetTester tester) async {
  await expectLater(tester, meetsGuideline(androidTapTargetGuideline));
  await expectLater(tester, meetsGuideline(labeledTapTargetGuideline));
  await expectLater(tester, meetsGuideline(textContrastGuideline));
}

/// The signed-in home screen (the transaction list).
/// The first screen after signing in: the dashboard.
Finder homeScreen() => find.widgetWithText(AppBar, 'Home');

Finder transactionsScreen() => find.widgetWithText(AppBar, 'Transactions');

/// Opens a section from the navigation bar (phones) or rail (wider windows).
Future<void> openSection(WidgetTester tester, String label) {
  final bar = find.byType(NavigationBar);
  return tapAndSettle(
    tester,
    find.descendant(
      of: bar.evaluate().isEmpty ? find.byType(NavigationRail) : bar,
      matching: find.text(label),
    ),
  );
}
