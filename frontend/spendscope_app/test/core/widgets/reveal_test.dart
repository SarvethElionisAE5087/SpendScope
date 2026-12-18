import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/widgets/reveal.dart';

double opacityOf(WidgetTester tester, String text) => tester
    .widget<FadeTransition>(
      find.ancestor(of: find.text(text), matching: find.byType(FadeTransition)),
    )
    .opacity
    .value;

Future<void> show(WidgetTester tester, {bool lessMotion = false}) =>
    tester.pumpWidget(
      MediaQuery(
        data: MediaQueryData(disableAnimations: lessMotion),
        child: const Directionality(
          textDirection: TextDirection.ltr,
          child: Column(
            children: [
              Reveal(child: Text('first')),
              Reveal(order: 3, child: Text('fourth')),
            ],
          ),
        ),
      ),
    );

void main() {
  testWidgets('cards fade in one after another, then stay', (tester) async {
    await show(tester);
    expect(opacityOf(tester, 'first'), 0);

    await tester.pump(const Duration(milliseconds: 150));
    // The first card is on its way; the fourth has not started yet.
    expect(opacityOf(tester, 'first'), greaterThan(0));
    expect(opacityOf(tester, 'fourth'), 0);

    await tester.pumpAndSettle();
    expect(opacityOf(tester, 'first'), 1);
    expect(opacityOf(tester, 'fourth'), 1);
  });

  testWidgets('with less motion, everything is simply there', (tester) async {
    await show(tester, lessMotion: true);

    expect(opacityOf(tester, 'first'), 1);
    expect(opacityOf(tester, 'fourth'), 1);
    expect(tester.binding.hasScheduledFrame, isFalse);
  });

  testWidgets('a long list does not trickle in forever', (tester) async {
    await tester.pumpWidget(
      const Directionality(
        textDirection: TextDirection.ltr,
        child: Reveal(order: 500, child: Text('late')),
      ),
    );

    await tester.pump(Reveal.duration + Reveal.step * Reveal.maxOrder);
    expect(opacityOf(tester, 'late'), 1);
  });
}
