import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/theme/app_theme.dart';
import 'package:spendscope_app/core/theme/app_colors.dart';
import 'package:spendscope_app/core/widgets/status_progress.dart';

void main() {
  for (final (name, theme, amber) in [
    ('light', AppTheme.light, AppColors.amber700),
    ('dark', AppTheme.dark, AppColors.amber300),
  ]) {
    testWidgets('green, then amber near the limit, then red ($name)', (
      tester,
    ) async {
      final scheme = theme.colorScheme;
      await tester.pumpWidget(
        MaterialApp(
          theme: theme,
          home: const Scaffold(
            body: Column(
              children: [
                StatusProgress(percent: '40.00', status: 'ok'),
                StatusProgress(percent: '85.00', status: 'warning'),
                StatusProgress(percent: '112.00', status: 'exceeded'),
              ],
            ),
          ),
        ),
      );

      final bars = tester
          .widgetList<LinearProgressIndicator>(
            find.byType(LinearProgressIndicator),
          )
          .toList();
      expect(bars.map((bar) => bar.color), [
        scheme.primary,
        amber,
        scheme.error,
      ]);
      expect(bars.every((bar) => bar.minHeight == 10), isTrue);
      // Colour is never the only signal.
      expect(find.text('On track'), findsOneWidget);
      expect(find.text('Near the limit'), findsOneWidget);
      expect(find.text('Over budget'), findsOneWidget);
    });

    testWidgets('its words meet 4.5:1 ($name)', (tester) async {
      final semantics = tester.ensureSemantics();
      await tester.pumpWidget(
        MaterialApp(
          theme: theme,
          home: const Scaffold(
            body: Card(
              child: Column(
                children: [
                  StatusProgress(percent: '85.00', status: 'warning'),
                  StatusProgress(percent: '112.00', status: 'exceeded'),
                ],
              ),
            ),
          ),
        ),
      );

      await expectLater(tester, meetsGuideline(textContrastGuideline));
      semantics.dispose();
    });
  }
}
