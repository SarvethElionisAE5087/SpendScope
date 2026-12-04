import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';
import '../../helpers/pump_app.dart';

const String password = 'violet kettle 47 river';

Future<void> openLogin(
  WidgetTester tester,
  FakeBackend backend, {
  InMemoryTokenStore? store,
}) async {
  await pumpSpendScopeApp(tester, backend: backend, tokenStore: store);
  await tapAndSettle(tester, find.widgetWithText(OutlinedButton, 'Log in'));
}

Future<void> submitLogin(
  WidgetTester tester, {
  String email = 'asha@example.test',
}) async {
  await enterField(tester, 'Email', email);
  await enterField(tester, 'Password', password);
  await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Log in'));
}

void main() {
  testWidgets(
    'an onboarded user lands on the transaction list and the token is stored',
    (tester) async {
      final store = InMemoryTokenStore();
      final backend = FakeBackend()
        ..reply(
          'POST',
          'auth/login',
          200,
          authResponseJson(onboardingCompleted: true),
        );
      replyWithEmptyHome(backend);
      await openLogin(tester, backend, store: store);

      await submitLogin(tester, email: '  asha@example.test ');

      expect(homeScreen(), findsOneWidget);
      expect(store.refreshToken, 'rt_test-refresh-1');
      expect(backend.lastBody('POST', 'auth/login'), {
        'email': 'asha@example.test',
        'password': password,
        'device_name': 'SpendScope for Android',
      });
    },
  );

  testWidgets('a user who has not finished onboarding goes to onboarding', (
    tester,
  ) async {
    final backend = FakeBackend()
      ..reply('POST', 'auth/login', 200, authResponseJson())
      ..reply('GET', 'users/me/profile', 200, profileJson());
    await openLogin(tester, backend);

    await submitLogin(tester);

    expect(find.text('Currency and region'), findsOneWidget);
  });

  testWidgets('empty or malformed input is caught before sending', (
    tester,
  ) async {
    final backend = FakeBackend();
    await openLogin(tester, backend);

    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Log in'));
    expect(find.text('Enter your email address.'), findsOneWidget);
    expect(find.text('Enter your password.'), findsOneWidget);

    await enterField(tester, 'Email', 'not-an-email');
    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Log in'));
    expect(find.textContaining('Enter a valid email address'), findsOneWidget);
    expect(backend.requests, isEmpty);
  });

  testWidgets('wrong credentials show one message for both fields', (
    tester,
  ) async {
    final backend = FakeBackend()
      ..on(
        'POST',
        'auth/login',
        (_) => FakeResponse.problem(401, 'invalid_credentials'),
      );
    await openLogin(tester, backend);

    await submitLogin(tester);

    expect(find.text('Email or password is incorrect.'), findsOneWidget);
    expect(find.text('Welcome back'), findsOneWidget);
  });

  testWidgets('too many attempts say how long to wait', (tester) async {
    final backend = FakeBackend()
      ..on(
        'POST',
        'auth/login',
        (_) => FakeResponse.problem(
          429,
          'rate_limited',
          headers: {'retry-after': '60'},
        ),
      );
    await openLogin(tester, backend);

    await submitLogin(tester);

    expect(
      find.text('Too many attempts. Try again in 60 seconds.'),
      findsOneWidget,
    );
  });

  testWidgets('no connection is explained', (tester) async {
    final backend = FakeBackend();
    await openLogin(tester, backend);
    backend.offline = true;

    await submitLogin(tester);

    expect(find.textContaining("Can't reach SpendScope"), findsOneWidget);
  });

  testWidgets('the password can be shown and hidden', (tester) async {
    await openLogin(tester, FakeBackend());
    EditableText passwordText() => tester.widget<EditableText>(
      find.descendant(
        of: fieldLabelled('Password'),
        matching: find.byType(EditableText),
      ),
    );

    expect(passwordText().obscureText, isTrue);
    await tapAndSettle(tester, find.byTooltip('Show password'));
    expect(passwordText().obscureText, isFalse);
    await tapAndSettle(tester, find.byTooltip('Hide password'));
    expect(passwordText().obscureText, isTrue);
  });

  for (final brightness in Brightness.values) {
    testWidgets('accessible in the ${brightness.name} theme', (tester) async {
      final semantics = tester.ensureSemantics();
      await pumpSpendScopeApp(tester, platformBrightness: brightness);
      await tapAndSettle(tester, find.widgetWithText(OutlinedButton, 'Log in'));

      await expectAccessible(tester);
      semantics.dispose();
    });
  }
}
