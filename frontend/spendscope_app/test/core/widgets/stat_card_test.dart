import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/theme/app_theme.dart';
import 'package:spendscope_app/core/widgets/stat_card.dart';

Future<void> show(WidgetTester tester, Widget child, {ThemeData? theme}) =>
    tester.pumpWidget(
      MaterialApp(
        theme: theme ?? AppTheme.light,
        home: Scaffold(body: Center(child: child)),
      ),
    );

TrendBadge badge(double percent, {bool goodWhenUp = true}) => TrendBadge(
  percent: percent,
  goodWhenUp: goodWhenUp,
  comparedWith: 'Nov',
  comparedWithInFull: 'November 2026',
);

void main() {
  testWidgets('a change is written out, for the eye and for screen readers', (
    tester,
  ) async {
    final semantics = tester.ensureSemantics();
    await show(
      tester,
      Column(children: [badge(12.4), badge(-8.6), badge(0.3)]),
    );

    expect(find.text('▲ 12% vs Nov'), findsOneWidget);
    expect(find.text('▼ 9% vs Nov'), findsOneWidget);
    expect(find.text('Same as Nov'), findsOneWidget);
    expect(find.bySemanticsLabel('Up 12 percent on November 2026'), findsOne);
    expect(find.bySemanticsLabel('Down 9 percent on November 2026'), findsOne);
    expect(find.bySemanticsLabel('About the same as November 2026'), findsOne);
    semantics.dispose();
  });

  testWidgets('green when the change is good, red when it is not', (
    tester,
  ) async {
    final scheme = AppTheme.light.colorScheme;
    Color backgroundOf(String text) {
      final box = tester.widget<DecoratedBox>(
        find.ancestor(of: find.text(text), matching: find.byType(DecoratedBox)),
      );
      return (box.decoration as BoxDecoration).color!;
    }

    await show(
      tester,
      Column(
        children: [
          badge(10), // income up: good
          badge(-10, goodWhenUp: false), // spending down: good
          badge(20, goodWhenUp: false), // spending up: not good
        ],
      ),
    );

    expect(backgroundOf('▲ 10% vs Nov'), scheme.primaryContainer);
    expect(backgroundOf('▼ 10% vs Nov'), scheme.primaryContainer);
    expect(backgroundOf('▲ 20% vs Nov'), scheme.errorContainer);
  });

  for (final (name, theme) in [
    ('light', AppTheme.light),
    ('dark', AppTheme.dark),
  ]) {
    testWidgets('cards and badges meet 4.5:1 in the $name theme', (
      tester,
    ) async {
      final semantics = tester.ensureSemantics();
      await show(
        tester,
        SizedBox(
          width: 360,
          child: Column(
            children: [
              StatCard(
                label: 'Income',
                amount: '₹85,000.00',
                icon: Icons.south_west,
                trend: badge(6),
              ),
              StatCard(
                label: 'Expenses',
                amount: '₹19,870.50',
                icon: Icons.north_east,
                trend: badge(30, goodWhenUp: false),
              ),
              StatCard(
                label: 'Income',
                amount: '₹1,000.00',
                icon: Icons.south_west,
                trend: badge(0),
                compact: true,
              ),
            ],
          ),
        ),
        theme: theme,
      );

      await expectLater(tester, meetsGuideline(textContrastGuideline));
      semantics.dispose();
    });
  }

  testWidgets('the compact card is shorter, for figures above a list', (
    tester,
  ) async {
    await show(
      tester,
      const SizedBox(
        width: 200,
        child: Column(
          children: [
            StatCard(label: 'Income', amount: '₹1.00', icon: Icons.south_west),
            StatCard(
              label: 'Income',
              amount: '₹1.00',
              icon: Icons.south_west,
              compact: true,
            ),
          ],
        ),
      ),
    );

    final cards = find.byType(StatCard);
    expect(
      tester.getSize(cards.last).height,
      lessThan(tester.getSize(cards.first).height),
    );
  });
}
