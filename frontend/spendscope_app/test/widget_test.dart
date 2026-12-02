import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers/pump_app.dart';

const String welcomeHeading = 'Take control of your money.';

void main() {
  testWidgets('starts on the welcome screen', (tester) async {
    await pumpSpendScopeApp(tester);

    expect(find.text(welcomeHeading), findsOneWidget);
  });

  testWidgets(
    'Get Started opens the registration placeholder and Back returns',
    (tester) async {
      await pumpSpendScopeApp(tester);

      await tapAndSettle(
        tester,
        find.widgetWithText(FilledButton, 'Get Started'),
      );
      expect(find.widgetWithText(AppBar, 'Create account'), findsOneWidget);
      // Placeholder only: no form that could collect credentials.
      expect(find.byType(TextField), findsNothing);

      await tapAndSettle(tester, find.byType(BackButton));
      expect(find.text(welcomeHeading), findsOneWidget);
    },
  );

  testWidgets(
    'Log in opens the login placeholder and "Back to welcome" returns',
    (tester) async {
      await pumpSpendScopeApp(tester);

      await tapAndSettle(tester, find.widgetWithText(OutlinedButton, 'Log in'));
      expect(find.widgetWithText(AppBar, 'Log in'), findsOneWidget);
      expect(find.byType(TextField), findsNothing);

      await tapAndSettle(tester, find.text('Back to welcome'));
      expect(find.text(welcomeHeading), findsOneWidget);
    },
  );
}
