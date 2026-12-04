import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/features/auth/presentation/change_password_screen.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';
import '../../helpers/pump_app.dart';

const String oldPassword = 'violet kettle 47 river';
const String newPassword = 'amber ladder 12 meadow';

Future<FakeBackend> openChangePassword(WidgetTester tester) async {
  final session = savedSession();
  await pumpSpendScopeApp(
    tester,
    backend: session.backend,
    tokenStore: session.store,
  );
  await tapAndSettle(tester, find.byTooltip('Account'));
  await tapAndSettle(tester, find.text('Change password'));
  return session.backend;
}

Future<void> fillAndSubmit(
  WidgetTester tester, {
  String confirmation = newPassword,
}) async {
  await enterField(tester, 'Current password', oldPassword);
  await enterField(tester, 'New password', newPassword);
  await enterField(tester, 'Confirm new password', confirmation);
  await tapAndSettle(
    tester,
    find.widgetWithText(FilledButton, 'Change password'),
  );
}

void main() {
  testWidgets('changes the password and returns home with a confirmation', (
    tester,
  ) async {
    final backend = await openChangePassword(tester);
    backend.reply('POST', 'auth/change-password', 204);

    await fillAndSubmit(tester);

    expect(backend.lastBody('POST', 'auth/change-password'), {
      'current_password': oldPassword,
      'new_password': newPassword,
    });
    expect(homeScreen(), findsOneWidget);
    expect(find.text(ChangePasswordScreen.successMessage), findsOneWidget);
  });

  testWidgets('the confirmation must match', (tester) async {
    final backend = await openChangePassword(tester);

    await fillAndSubmit(tester, confirmation: 'something else entirely');

    expect(find.text("The passwords don't match."), findsOneWidget);
    expect(backend.requestsTo('POST', 'auth/change-password'), isEmpty);
  });

  testWidgets('a wrong current password is shown on that field', (
    tester,
  ) async {
    final backend = await openChangePassword(tester);
    backend.on(
      'POST',
      'auth/change-password',
      (_) => FakeResponse.problem(
        422,
        'validation_error',
        errors: [
          {
            'field': 'current_password',
            'message': 'The current password is incorrect.',
          },
        ],
      ),
    );

    await fillAndSubmit(tester);

    expect(find.text('The current password is incorrect.'), findsOneWidget);
    expect(find.text('Choose a new password'), findsOneWidget);
  });

  testWidgets('Back returns to the transaction list without changes', (
    tester,
  ) async {
    final backend = await openChangePassword(tester);

    await tapAndSettle(tester, find.byType(BackButton));

    expect(homeScreen(), findsOneWidget);
    expect(backend.requestsTo('POST', 'auth/change-password'), isEmpty);
  });

  for (final brightness in Brightness.values) {
    testWidgets('accessible in the ${brightness.name} theme', (tester) async {
      final semantics = tester.ensureSemantics();
      final session = savedSession();
      await pumpSpendScopeApp(
        tester,
        backend: session.backend,
        tokenStore: session.store,
        platformBrightness: brightness,
      );
      await expectAccessible(tester); // the transaction list

      await tapAndSettle(tester, find.byTooltip('Account'));
      await tapAndSettle(tester, find.text('Change password'));
      await expectAccessible(tester);
      semantics.dispose();
    });
  }
}
