import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/widgets/responsive.dart';

Future<void> show(WidgetTester tester, double width, Widget child) =>
    tester.pumpWidget(
      Directionality(
        textDirection: TextDirection.ltr,
        child: Align(
          alignment: Alignment.topLeft,
          child: SizedBox(width: width, child: child),
        ),
      ),
    );

Widget box(String label) => SizedBox(height: 40, child: Text(label));

void main() {
  testWidgets('two columns from 800 px, one below', (tester) async {
    final columns = TwoColumns(
      left: [box('a1'), box('a2')],
      right: [box('b1')],
    );

    await show(tester, 1000, columns);
    expect(
      tester.getTopLeft(find.text('b1')).dy,
      tester.getTopLeft(find.text('a1')).dy,
    );
    expect(tester.getTopLeft(find.text('b1')).dx, greaterThan(400));

    await show(tester, 500, columns);
    expect(tester.getTopLeft(find.text('b1')).dx, 0);
    expect(
      tester.getTopLeft(find.text('b1')).dy,
      greaterThan(tester.getTopLeft(find.text('a2')).dy),
    );
  });

  testWidgets('cards two per row from 800 px, one below', (tester) async {
    final grid = CardGrid(children: [box('1'), box('2'), box('3')]);

    await show(tester, 1000, grid);
    expect(
      tester.getTopLeft(find.text('2')).dy,
      tester.getTopLeft(find.text('1')).dy,
    );
    expect(tester.getTopLeft(find.text('3')).dx, 0);

    await show(tester, 500, grid);
    expect(tester.getTopLeft(find.text('2')).dx, 0);
  });
}
