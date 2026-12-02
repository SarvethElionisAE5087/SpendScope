import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';
import '../../helpers/pump_app.dart';

/// Opens the app with a signed-in user who has not finished onboarding. The
/// backend accepts profile updates and completes onboarding.
Future<FakeBackend> openOnboarding(
  WidgetTester tester, {
  Size size = phoneSize,
  Brightness brightness = Brightness.light,
}) async {
  final session = savedSession(onboardingCompleted: false);
  session.backend
    ..on(
      'PATCH',
      'users/me/profile',
      (request) => FakeResponse(200, {
        ...profileJson(),
        ...request.data as Map<String, dynamic>,
      }),
    )
    ..reply(
      'POST',
      'users/me/onboarding/complete',
      200,
      meJson(onboardingCompleted: true),
    );
  await pumpSpendScopeApp(
    tester,
    backend: session.backend,
    tokenStore: session.store,
    size: size,
    platformBrightness: brightness,
  );
  return session.backend;
}

Future<void> chooseFromDropdown(
  WidgetTester tester,
  String currentLabel,
  String newLabel,
) async {
  await tapAndSettle(tester, find.text(currentLabel));
  await tapAndSettle(tester, find.text(newLabel).last);
}

Future<void> continueToDetails(WidgetTester tester) =>
    tapAndSettle(tester, find.widgetWithText(FilledButton, 'Continue'));

void main() {
  testWidgets('step 1 is pre-filled with the India defaults', (tester) async {
    await openOnboarding(tester);

    expect(find.text('Step 1 of 2'), findsOneWidget);
    expect(find.text('Indian rupee (INR)'), findsOneWidget);
    expect(find.text('India (1,00,000.00)'), findsOneWidget);
    expect(find.text('India (Asia/Kolkata)'), findsOneWidget);
  });

  testWidgets('step 1 saves the chosen currency, format and time zone', (
    tester,
  ) async {
    final backend = await openOnboarding(tester);

    await chooseFromDropdown(tester, 'Indian rupee (INR)', 'US dollar (USD)');
    await continueToDetails(tester);

    expect(backend.lastBody('PATCH', 'users/me/profile'), {
      'base_currency': 'USD',
      'locale': 'en-IN',
      'time_zone': 'Asia/Kolkata',
    });
    expect(find.text('Step 2 of 2'), findsOneWidget);
    expect(find.text('About you'), findsOneWidget);
  });

  testWidgets(
    'finishing saves only the details given and opens the dashboard',
    (tester) async {
      final backend = await openOnboarding(tester);
      await continueToDetails(tester);

      await enterField(tester, 'Occupation', '  Teacher ');
      await enterField(tester, 'People in your household', '3');
      await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Finish'));

      expect(backend.lastBody('PATCH', 'users/me/profile'), {
        'occupation': 'Teacher',
        'household_size': 3,
      });
      expect(
        backend.requestsTo('POST', 'users/me/onboarding/complete'),
        hasLength(1),
      );
      expect(find.text('Hi, Asha'), findsOneWidget);
    },
  );

  testWidgets('the optional step can be skipped', (tester) async {
    final backend = await openOnboarding(tester);
    await continueToDetails(tester);

    await tapAndSettle(tester, find.text('Skip for now'));

    // Only step 1 was saved.
    expect(backend.requestsTo('PATCH', 'users/me/profile'), hasLength(1));
    expect(find.text('Hi, Asha'), findsOneWidget);
  });

  testWidgets('household size must be 1 to 50', (tester) async {
    final backend = await openOnboarding(tester);
    await continueToDetails(tester);

    await enterField(tester, 'People in your household', '51');
    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Finish'));

    expect(find.text('Enter a number from 1 to 50.'), findsOneWidget);
    expect(backend.requestsTo('POST', 'users/me/onboarding/complete'), isEmpty);
  });

  testWidgets('Back returns to step 1 and keeps the choices', (tester) async {
    await openOnboarding(tester);
    await chooseFromDropdown(tester, 'Indian rupee (INR)', 'Euro (EUR)');
    await continueToDetails(tester);

    await tapAndSettle(tester, find.byType(BackButton));

    expect(find.text('Step 1 of 2'), findsOneWidget);
    expect(find.text('Euro (EUR)'), findsOneWidget);
  });

  testWidgets('a failed save is explained and nothing moves on', (
    tester,
  ) async {
    final backend = await openOnboarding(tester);
    backend.offline = true;

    await continueToDetails(tester);

    expect(find.textContaining("Can't reach SpendScope"), findsOneWidget);
    expect(find.text('Step 1 of 2'), findsOneWidget);
  });

  testWidgets('a profile that cannot be loaded can be retried', (tester) async {
    final session = savedSession(onboardingCompleted: false);
    session.backend.on(
      'GET',
      'users/me/profile',
      (_) => FakeResponse.problem(503, 'service_unavailable'),
    );
    await pumpSpendScopeApp(
      tester,
      backend: session.backend,
      tokenStore: session.store,
    );
    expect(find.textContaining('having trouble'), findsOneWidget);

    session.backend.reply('GET', 'users/me/profile', 200, profileJson());
    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Try again'));

    expect(find.text('Currency and region'), findsOneWidget);
  });

  testWidgets('wide windows: centred and not stretched', (tester) async {
    await openOnboarding(tester, size: desktopSize);

    final card = tester.getRect(find.byType(Card));
    expect(card.width, lessThanOrEqualTo(560));
    expect(card.center.dx, moreOrLessEquals(desktopSize.width / 2));
  });

  for (final brightness in Brightness.values) {
    testWidgets('both steps accessible in the ${brightness.name} theme', (
      tester,
    ) async {
      final semantics = tester.ensureSemantics();
      await openOnboarding(tester, brightness: brightness);
      await expectAccessible(tester);

      await continueToDetails(tester);
      await expectAccessible(tester);
      semantics.dispose();
    });
  }
}
