import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/features/auth/presentation/session_controller.dart';
import 'package:spendscope_app/features/profile/data/profile_api.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';
import '../../helpers/pump_app.dart';

const String welcomeHeading = 'Take control of your money.';

Future<void> openAccountMenu(WidgetTester tester) =>
    tapAndSettle(tester, find.byTooltip('Account'));

void main() {
  group('start-up', () {
    testWidgets('a saved session opens the app signed in', (tester) async {
      final session = savedSession();

      await pumpSpendScopeApp(
        tester,
        backend: session.backend,
        tokenStore: session.store,
      );

      expect(find.text('Hi, Asha'), findsOneWidget);
      expect(session.backend.lastBody('POST', 'auth/refresh'), {
        'refresh_token': 'rt_saved',
      });
      // The renewed access token is used for the account request.
      expect(
        session.backend
            .requestsTo('GET', 'users/me')
            .single
            .headers['Authorization'],
        'Bearer access-2',
      );
    });

    testWidgets('a saved session that was not onboarded resumes onboarding', (
      tester,
    ) async {
      final session = savedSession(onboardingCompleted: false);

      await pumpSpendScopeApp(
        tester,
        backend: session.backend,
        tokenStore: session.store,
      );

      expect(find.text('Currency and region'), findsOneWidget);
    });

    testWidgets('a rejected saved session is deleted and shows welcome', (
      tester,
    ) async {
      final store = InMemoryTokenStore('rt_revoked');
      final backend = FakeBackend()
        ..on(
          'POST',
          'auth/refresh',
          (_) => FakeResponse.problem(401, 'token_expired'),
        );

      await pumpSpendScopeApp(tester, backend: backend, tokenStore: store);

      expect(find.text(welcomeHeading), findsOneWidget);
      expect(store.refreshToken, isNull);
    });

    testWidgets('offline: the session is kept and can be retried', (
      tester,
    ) async {
      final session = savedSession();
      session.backend.offline = true;

      await pumpSpendScopeApp(
        tester,
        backend: session.backend,
        tokenStore: session.store,
      );
      expect(find.text("Can't connect right now"), findsOneWidget);
      expect(await session.store.readRefreshToken(), 'rt_saved');

      session.backend.offline = false;
      await tapAndSettle(
        tester,
        find.widgetWithText(FilledButton, 'Try again'),
      );

      expect(find.text('Hi, Asha'), findsOneWidget);
    });

    testWidgets('offline: the user can still log out on this device', (
      tester,
    ) async {
      final session = savedSession();
      session.backend.offline = true;
      await pumpSpendScopeApp(
        tester,
        backend: session.backend,
        tokenStore: session.store,
      );

      await tapAndSettle(tester, find.text('Log out on this device'));

      expect(find.text(welcomeHeading), findsOneWidget);
      expect(await session.store.readRefreshToken(), isNull);
    });
  });

  testWidgets('log out ends the session on the backend and on the device', (
    tester,
  ) async {
    final session = savedSession();
    session.backend.reply('POST', 'auth/logout', 204);
    await pumpSpendScopeApp(
      tester,
      backend: session.backend,
      tokenStore: session.store,
    );

    await openAccountMenu(tester);
    await tapAndSettle(tester, find.text('Log out'));

    expect(find.text(welcomeHeading), findsOneWidget);
    expect(session.backend.requestsTo('POST', 'auth/logout'), hasLength(1));
    expect(await session.store.readRefreshToken(), isNull);
  });

  testWidgets(
    'an expired session during use shows why the user was signed out',
    (tester) async {
      final session = savedSession();
      await pumpSpendScopeApp(
        tester,
        backend: session.backend,
        tokenStore: session.store,
      );
      session.backend
        ..on(
          'GET',
          'users/me/profile',
          (_) => FakeResponse.problem(401, 'token_expired'),
        )
        ..on(
          'POST',
          'auth/refresh',
          (_) => FakeResponse.problem(401, 'token_expired'),
        );

      // A signed-in request finds the access token expired, and the refresh
      // is rejected too (for example, signed out from another device).
      final container = ProviderScope.containerOf(
        tester.element(find.text('Hi, Asha')),
      );
      await tester.runAsync(() async {
        try {
          await container.read(profileApiProvider).getProfile();
        } on Object {
          // Expected: the request fails with 401.
        }
      });
      await tester.pumpAndSettle();

      expect(find.text(welcomeHeading), findsOneWidget);
      expect(find.text(SessionController.sessionEndedNotice), findsOneWidget);
    },
  );
}
