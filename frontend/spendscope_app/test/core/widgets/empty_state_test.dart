import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/theme/app_theme.dart';
import 'package:spendscope_app/core/widgets/empty_state.dart';

Future<void> show(WidgetTester tester, Widget child, {ThemeData? theme}) =>
    tester.pumpWidget(
      MaterialApp(
        theme: theme ?? AppTheme.light,
        home: Scaffold(body: child),
      ),
    );

void main() {
  testWidgets('a title as a heading, a message, and an action', (tester) async {
    final semantics = tester.ensureSemantics();
    var tapped = 0;
    await show(
      tester,
      EmptyState(
        icon: Icons.receipt_long_outlined,
        title: 'No transactions yet',
        message: 'Add your first expense or income to see it here.',
        actionLabel: 'Add transaction',
        onAction: () => tapped++,
      ),
    );

    expect(
      tester.getSemantics(find.text('No transactions yet')),
      matchesSemantics(label: 'No transactions yet', isHeader: true),
    );
    expect(
      find.text('Add your first expense or income to see it here.'),
      findsOneWidget,
    );
    await tester.tap(find.widgetWithText(FilledButton, 'Add transaction'));
    expect(tapped, 1);
    semantics.dispose();
  });

  testWidgets('no button without an action', (tester) async {
    await show(
      tester,
      const EmptyState(
        icon: Icons.savings_outlined,
        title: 'No savings goals yet',
        message: 'Add one, such as an emergency fund.',
      ),
    );

    expect(find.byType(FilledButton), findsNothing);
  });

  for (final (name, theme) in [
    ('light', AppTheme.light),
    ('dark', AppTheme.dark),
  ]) {
    testWidgets('meets the accessibility guidelines in the $name theme', (
      tester,
    ) async {
      final semantics = tester.ensureSemantics();
      await show(
        tester,
        EmptyState(
          icon: Icons.forum_outlined,
          title: 'No chats yet',
          message: 'Start one to ask about your spending.',
          actionLabel: 'New chat',
          onAction: () {},
        ),
        theme: theme,
      );

      await expectLater(tester, meetsGuideline(textContrastGuideline));
      await expectLater(tester, meetsGuideline(androidTapTargetGuideline));
      await expectLater(tester, meetsGuideline(labeledTapTargetGuideline));
      semantics.dispose();
    });
  }
}
