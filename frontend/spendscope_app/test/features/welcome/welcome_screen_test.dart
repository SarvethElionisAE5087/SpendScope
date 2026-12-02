import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/layout/app_layout.dart';
import 'package:spendscope_app/features/welcome/presentation/widgets/finance_hero_illustration.dart';

import '../../helpers/pump_app.dart';

const String heading = 'Take control of your money.';
const String description =
    'Track expenses, manage budgets and understand your financial habits '
    'with your personal finance companion.';

void main() {
  testWidgets('shows the brand, tagline, message, actions and footer', (
    tester,
  ) async {
    await pumpSpendScopeApp(tester);

    expect(find.text('SpendScope'), findsOneWidget);
    expect(
      find.text('Your Money. Your Control. Your Clarity.'),
      findsOneWidget,
    );
    expect(find.byType(FinanceHeroIllustration), findsOneWidget);
    expect(find.text(heading), findsOneWidget);
    expect(find.text(description), findsOneWidget);
    expect(find.widgetWithText(FilledButton, 'Get Started'), findsOneWidget);
    expect(find.widgetWithText(OutlinedButton, 'Log in'), findsOneWidget);
    expect(find.text('Private by design'), findsOneWidget);
  });

  group('responsive layout', () {
    testWidgets('phone: illustration above the message', (tester) async {
      await pumpSpendScopeApp(tester, size: phoneSize);

      final hero = tester.getRect(find.byType(FinanceHeroIllustration));
      expect(hero.bottom, lessThan(tester.getRect(find.text(heading)).top));
    });

    testWidgets('narrow desktop window: single column with a maximum width', (
      tester,
    ) async {
      await pumpSpendScopeApp(tester, size: const Size(760, 900));

      final hero = tester.getRect(find.byType(FinanceHeroIllustration));
      expect(hero.bottom, lessThan(tester.getRect(find.text(heading)).top));
      expect(hero.width, lessThanOrEqualTo(AppLayout.singleColumnMaxWidth));
      expect(hero.center.dx, moreOrLessEquals(760 / 2));
    });

    testWidgets('wide desktop window: side by side, centred, not stretched', (
      tester,
    ) async {
      await pumpSpendScopeApp(tester, size: desktopSize);

      final hero = tester.getRect(find.byType(FinanceHeroIllustration));
      final headingRect = tester.getRect(find.text(heading));
      final getStarted = tester.getRect(
        find.widgetWithText(FilledButton, 'Get Started'),
      );
      final sideMargin = (desktopSize.width - AppLayout.wideMaxWidth) / 2;

      expect(hero.right, lessThan(headingRect.left));
      expect(hero.left, moreOrLessEquals(sideMargin));
      expect(
        getStarted.right,
        moreOrLessEquals(desktopSize.width - sideMargin),
      );
    });

    testWidgets(
      'small phone with 200% text: everything reachable, no overflow',
      (tester) async {
        await pumpSpendScopeApp(tester, size: smallPhoneSize, textScale: 2.0);

        await tester.ensureVisible(find.text('Private by design'));
        await tester.pumpAndSettle();
        expect(tester.takeException(), isNull);
      },
    );
  });

  group('themes', () {
    Brightness shownBrightness(WidgetTester tester) =>
        Theme.of(tester.element(find.text(heading))).brightness;

    testWidgets('follows the system theme by default', (tester) async {
      await pumpSpendScopeApp(tester, platformBrightness: Brightness.dark);

      expect(shownBrightness(tester), Brightness.dark);
    });

    testWidgets('theme switch toggles between light and dark', (tester) async {
      await pumpSpendScopeApp(tester, platformBrightness: Brightness.light);
      expect(shownBrightness(tester), Brightness.light);

      await tapAndSettle(tester, find.byTooltip('Switch to dark theme'));
      expect(shownBrightness(tester), Brightness.dark);

      await tapAndSettle(tester, find.byTooltip('Switch to light theme'));
      expect(shownBrightness(tester), Brightness.light);
    });
  });

  group('accessibility', () {
    for (final brightness in Brightness.values) {
      testWidgets('tap targets and text contrast (${brightness.name} theme)', (
        tester,
      ) async {
        final semantics = tester.ensureSemantics();
        await pumpSpendScopeApp(tester, platformBrightness: brightness);

        await expectLater(tester, meetsGuideline(androidTapTargetGuideline));
        await expectLater(tester, meetsGuideline(labeledTapTargetGuideline));
        await expectLater(tester, meetsGuideline(textContrastGuideline));
        semantics.dispose();
      });
    }

    testWidgets('heading is a header and the illustration has a label', (
      tester,
    ) async {
      final semantics = tester.ensureSemantics();
      await pumpSpendScopeApp(tester);

      expect(
        tester.getSemantics(find.text(heading)),
        isSemantics(isHeader: true),
      );
      expect(
        find.bySemanticsLabel('Illustration of spending and savings charts'),
        findsOneWidget,
      );
      semantics.dispose();
    });
  });
}
