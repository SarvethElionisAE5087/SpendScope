import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/theme/app_theme.dart';
import 'package:spendscope_app/core/widgets/hero_card.dart';

import '../../app/theme/app_theme_test.dart' show contrastRatio;

void main() {
  for (final (name, theme) in [
    ('light', AppTheme.light),
    ('dark', AppTheme.dark),
  ]) {
    testWidgets('text on it meets 4.5:1 in the $name theme', (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          theme: theme,
          home: const Scaffold(
            body: HeroCard(child: Text('₹48,000.00 this month')),
          ),
        ),
      );
      final context = tester.element(find.byType(HeroCard));
      final foreground = HeroCard.foregroundOf(context);

      final text = tester.widget<RichText>(find.byType(RichText).last);
      expect(text.text.style?.color, foreground);
      for (final colour in HeroCard.coloursOf(context)) {
        expect(contrastRatio(foreground, colour), greaterThanOrEqualTo(4.5));
      }
    });
  }
}
