import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/features/auth/data/auth_api.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';
import '../../helpers/pump_app.dart';

const String password = 'violet kettle 47 river';

Future<void> openRegistration(
  WidgetTester tester,
  FakeBackend backend, {
  Size size = phoneSize,
}) async {
  await pumpSpendScopeApp(tester, backend: backend, size: size);
  await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Get Started'));
}

Future<void> fillForm(WidgetTester tester, {bool acceptTerms = true}) async {
  await enterField(tester, 'Name', ' Asha ');
  await enterField(tester, 'Email', 'asha@example.test');
  await enterField(tester, 'Password', password);
  if (acceptTerms) {
    await tapAndSettle(tester, find.text(adultBox));
    await tapAndSettle(tester, find.text(termsBox));
  }
}

Future<void> submit(WidgetTester tester) =>
    tapAndSettle(tester, find.widgetWithText(FilledButton, 'Create account'));

const String adultBox = 'I am 18 or older.';
const String termsBox = 'I accept the Terms of Use and Privacy Notice.';

void main() {
  testWidgets('creates the account with consent and continues to onboarding', (
    tester,
  ) async {
    final store = InMemoryTokenStore();
    final backend = FakeBackend()
      ..reply('POST', 'auth/register', 201, authResponseJson())
      ..reply('GET', 'users/me/profile', 200, profileJson());
    await pumpSpendScopeApp(tester, backend: backend, tokenStore: store);
    await tapAndSettle(
      tester,
      find.widgetWithText(FilledButton, 'Get Started'),
    );

    await fillForm(tester);
    await submit(tester);

    expect(backend.lastBody('POST', 'auth/register'), {
      'email': 'asha@example.test',
      'password': password,
      'display_name': 'Asha',
      'device_name': 'SpendScope for Android',
      'accepted_terms_version': currentTermsVersion,
      'confirmed_adult': true,
    });
    expect(store.refreshToken, 'rt_test-refresh-1');
    expect(find.text('Currency and region'), findsOneWidget);
  });

  testWidgets('every field and the terms are checked before sending', (
    tester,
  ) async {
    final backend = FakeBackend();
    await openRegistration(tester, backend);

    await submit(tester);

    expect(find.text('Enter your name.'), findsOneWidget);
    expect(find.text('Enter your email address.'), findsOneWidget);
    expect(find.text('Choose a password.'), findsOneWidget);
    expect(
      find.text('You must be 18 or older to use SpendScope.'),
      findsOneWidget,
    );
    expect(
      find.text('Please accept the terms to create an account.'),
      findsOneWidget,
    );
    expect(backend.requests, isEmpty);
  });

  testWidgets('a short password is rejected in the app', (tester) async {
    final backend = FakeBackend();
    await openRegistration(tester, backend);

    await fillForm(tester);
    await enterField(tester, 'Password', 'short');
    await submit(tester);

    expect(find.text('Use at least 10 characters.'), findsOneWidget);
    expect(backend.requests, isEmpty);
  });

  testWidgets('without accepting the terms nothing is sent', (tester) async {
    final backend = FakeBackend();
    await openRegistration(tester, backend);

    await fillForm(tester, acceptTerms: false);
    await submit(tester);

    expect(
      find.text('Please accept the terms to create an account.'),
      findsOneWidget,
    );
    expect(backend.requests, isEmpty);
  });

  testWidgets(
    'a registered email is reported on the email field until edited',
    (tester) async {
      final backend = FakeBackend()
        ..on(
          'POST',
          'auth/register',
          (_) => FakeResponse.problem(
            409,
            'email_taken',
            detail: 'An account with this email already exists.',
          ),
        );
      await openRegistration(tester, backend);
      await fillForm(tester);

      await submit(tester);
      expect(
        find.text('An account with this email already exists.'),
        findsOneWidget,
      );

      await submit(tester); // unchanged: not sent again
      expect(backend.requestsTo('POST', 'auth/register'), hasLength(1));

      await enterField(tester, 'Email', 'asha2@example.test');
      expect(
        find.text('An account with this email already exists.'),
        findsNothing,
      );
    },
  );

  testWidgets("the backend's password rules are shown on the password field", (
    tester,
  ) async {
    final backend = FakeBackend()
      ..on(
        'POST',
        'auth/register',
        (_) => FakeResponse.problem(
          422,
          'validation_error',
          errors: [
            {
              'field': 'password',
              'message':
                  'This password is too common. Choose a less common one.',
            },
          ],
        ),
      );
    await openRegistration(tester, backend);
    await fillForm(tester);

    await submit(tester);

    expect(
      find.text('This password is too common. Choose a less common one.'),
      findsOneWidget,
    );
  });

  testWidgets('fits a small phone with large text', (tester) async {
    await openRegistration(tester, FakeBackend(), size: smallPhoneSize);
    tester.platformDispatcher.textScaleFactorTestValue = 2.0;
    await tester.pumpAndSettle();

    await tester.ensureVisible(find.text('Already have an account? Log in'));
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);
  });

  for (final brightness in Brightness.values) {
    testWidgets('accessible in the ${brightness.name} theme', (tester) async {
      final semantics = tester.ensureSemantics();
      await pumpSpendScopeApp(tester, platformBrightness: brightness);
      await tapAndSettle(
        tester,
        find.widgetWithText(FilledButton, 'Get Started'),
      );
      await submit(tester); // show the error messages too

      await expectAccessible(tester);
      semantics.dispose();
    });
  }

  testWidgets(
    'after a failed submit, each error clears as its field is fixed',
    (tester) async {
      // Found on the emulator: errors used to stay until the next submit.
      await openRegistration(tester, FakeBackend());
      await submit(tester);
      expect(find.text('Enter your name.'), findsOneWidget);
      expect(find.text('Choose a password.'), findsOneWidget);

      await enterField(tester, 'Name', 'Asha');
      await tester.pumpAndSettle();
      expect(find.text('Enter your name.'), findsNothing);
      expect(find.text('Choose a password.'), findsOneWidget);

      await tapAndSettle(tester, find.text(termsBox));
      expect(
        find.text('Please accept the terms to create an account.'),
        findsNothing,
      );
    },
  );

  testWidgets('without confirming 18 or older nothing is sent', (tester) async {
    final backend = FakeBackend();
    await openRegistration(tester, backend);

    await fillForm(tester, acceptTerms: false);
    await tapAndSettle(tester, find.text(termsBox));
    await submit(tester);

    expect(
      find.text('You must be 18 or older to use SpendScope.'),
      findsOneWidget,
    );
    expect(backend.requests, isEmpty);
  });

  testWidgets('the documents can be read before signing up', (tester) async {
    await openRegistration(tester, FakeBackend());

    await tapAndSettle(tester, find.text('Read the Privacy Notice'));
    expect(find.widgetWithText(AppBar, 'Privacy Notice'), findsOneWidget);

    await tapAndSettle(tester, find.byType(BackButton));
    expect(find.widgetWithText(AppBar, 'Create account'), findsOneWidget);
  });
}
