import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/features/auth/data/auth_api.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';
import '../../helpers/pump_app.dart';

const String adultBox = 'I am 18 or older.';
const String termsBox = 'I accept the Terms of Use and Privacy Notice.';

Future<FakeBackend> openWithOldConsent(
  WidgetTester tester, {
  Brightness brightness = Brightness.light,
}) async {
  final session = savedSession(acceptedCurrentTerms: false);
  session.backend.reply(
    'POST',
    'users/me/terms',
    200,
    meJson(onboardingCompleted: true),
  );
  await pumpSpendScopeApp(
    tester,
    backend: session.backend,
    tokenStore: session.store,
    platformBrightness: brightness,
  );
  return session.backend;
}

void main() {
  test('the app shows exactly the documents in docs/legal', () {
    for (final name in ['PRIVACY_NOTICE.md', 'TERMS_OF_USE.md']) {
      String read(String path) =>
          File(path).readAsStringSync().replaceAll('\r\n', '\n');
      expect(
        read('assets/legal/$name'),
        read('../../docs/legal/$name'),
        reason: 'copy docs/legal/$name to assets/legal/ after editing it',
      );
    }
  });

  test('both documents state the version the app asks users to accept', () {
    for (final name in ['PRIVACY_NOTICE.md', 'TERMS_OF_USE.md']) {
      final text = File('assets/legal/$name').readAsStringSync();
      expect(text, contains('Version $currentTermsVersion ·'), reason: name);
    }
    expect(
      File('assets/legal/PRIVACY_NOTICE.md').readAsStringSync(),
      contains('this is version $currentTermsVersion.'),
    );
  });

  test('the documents have no placeholders left', () {
    for (final name in ['PRIVACY_NOTICE.md', 'TERMS_OF_USE.md']) {
      final text = File('assets/legal/$name').readAsStringSync();
      // Square brackets only in [links](target).
      expect(RegExp(r'\[[^\]]*\](?!\()').hasMatch(text), isFalse, reason: name);
    }
  });

  group('an account that accepted an older version', () {
    testWidgets('is asked to accept the current terms first', (tester) async {
      final backend = await openWithOldConsent(tester);

      expect(find.text('Please review our updated terms'), findsOneWidget);
      final accept = find.widgetWithText(FilledButton, 'Accept and continue');
      expect(tester.widget<FilledButton>(accept).onPressed, isNull);

      await tapAndSettle(tester, find.text(adultBox));
      expect(tester.widget<FilledButton>(accept).onPressed, isNull);
      await tapAndSettle(tester, find.text(termsBox));
      await tapAndSettle(tester, accept);

      expect(backend.lastBody('POST', 'users/me/terms'), {
        'version': currentTermsVersion,
        'confirmed_adult': true,
      });
      expect(homeScreen(), findsOneWidget);
    });

    testWidgets('can read both documents first', (tester) async {
      await openWithOldConsent(tester);

      await tapAndSettle(tester, find.text('Read the Terms of Use'));
      expect(find.widgetWithText(AppBar, 'Terms of Use'), findsOneWidget);
      expect(find.text('1. Who can use SpendScope'), findsOneWidget);

      // The link inside the terms opens the privacy notice.
      await tapAndSettle(tester, find.text('Privacy Notice'));
      expect(find.widgetWithText(AppBar, 'Privacy Notice'), findsOneWidget);
      expect(
        find.textContaining('privacy@spendscope.app', findRichText: true),
        findsWidgets,
      );

      await tapAndSettle(tester, find.byType(BackButton));
      await tapAndSettle(tester, find.byType(BackButton));
      expect(find.text('Please review our updated terms'), findsOneWidget);
    });

    testWidgets('can delete the account instead', (tester) async {
      await openWithOldConsent(tester);

      await tapAndSettle(tester, find.text('Delete my account'));

      expect(find.text('Delete your account?'), findsOneWidget);
    });

    for (final brightness in Brightness.values) {
      testWidgets('accessible in the ${brightness.name} theme', (tester) async {
        final semantics = tester.ensureSemantics();
        await openWithOldConsent(tester, brightness: brightness);

        await expectAccessible(tester);
        semantics.dispose();
      });
    }
  });

  testWidgets('More links to both documents', (tester) async {
    final session = savedSession();
    await pumpSpendScopeApp(
      tester,
      backend: session.backend,
      tokenStore: session.store,
    );
    await openSection(tester, 'More');

    await tapAndSettle(tester, find.widgetWithText(ListTile, 'Privacy Notice'));

    expect(find.widgetWithText(AppBar, 'Privacy Notice'), findsOneWidget);
    expect(find.text('In short'), findsOneWidget);
    await tapAndSettle(tester, find.byType(BackButton));
    expect(find.widgetWithText(AppBar, 'More'), findsOneWidget);
  });

  testWidgets('the privacy notice is accessible', (tester) async {
    final semantics = tester.ensureSemantics();
    final session = savedSession();
    await pumpSpendScopeApp(
      tester,
      backend: session.backend,
      tokenStore: session.store,
    );
    await openSection(tester, 'More');
    await tapAndSettle(tester, find.widgetWithText(ListTile, 'Privacy Notice'));

    await expectAccessible(tester);
    semantics.dispose();
  });
}
