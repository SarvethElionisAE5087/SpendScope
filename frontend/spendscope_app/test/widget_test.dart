import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'helpers/pump_app.dart';

const String welcomeHeading = 'Take control of your money.';

void main() {
  testWidgets('starts on the welcome screen without a saved session', (
    tester,
  ) async {
    await pumpSpendScopeApp(tester);

    expect(find.text(welcomeHeading), findsOneWidget);
  });

  testWidgets('Get Started opens registration and Back returns', (
    tester,
  ) async {
    await pumpSpendScopeApp(tester);

    await tapAndSettle(
      tester,
      find.widgetWithText(FilledButton, 'Get Started'),
    );
    expect(find.widgetWithText(AppBar, 'Create account'), findsOneWidget);

    await tapAndSettle(tester, find.byType(BackButton));
    expect(find.text(welcomeHeading), findsOneWidget);
  });

  testWidgets('Log in opens login and Back returns', (tester) async {
    await pumpSpendScopeApp(tester);

    await tapAndSettle(tester, find.widgetWithText(OutlinedButton, 'Log in'));
    expect(find.widgetWithText(AppBar, 'Log in'), findsOneWidget);

    await tapAndSettle(tester, find.byType(BackButton));
    expect(find.text(welcomeHeading), findsOneWidget);
  });

  testWidgets('login and registration link to each other', (tester) async {
    await pumpSpendScopeApp(tester);
    await tapAndSettle(tester, find.widgetWithText(OutlinedButton, 'Log in'));

    await tapAndSettle(
      tester,
      find.text('New to SpendScope? Create an account'),
    );
    expect(find.widgetWithText(AppBar, 'Create account'), findsOneWidget);

    await tapAndSettle(tester, find.text('Already have an account? Log in'));
    expect(find.widgetWithText(AppBar, 'Log in'), findsOneWidget);
  });
}
