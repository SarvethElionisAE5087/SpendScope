import 'package:flutter_test/flutter_test.dart';

import 'package:spendscope_app/app/router.dart';
import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/features/auth/data/account_user.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';

AccountUser user({required bool onboarded, bool termsAccepted = true}) =>
    AccountUser(
      id: 'id',
      email: 'asha@example.test',
      displayName: 'Asha',
      emailVerified: false,
      onboardingCompleted: onboarded,
      acceptedCurrentTerms: termsAccepted,
    );

void main() {
  const allLocations = [
    AppRoutes.welcome,
    AppRoutes.login,
    AppRoutes.register,
    AppRoutes.starting,
    AppRoutes.onboarding,
    AppRoutes.home,
    AppRoutes.dashboard,
    AppRoutes.transactions,
    AppRoutes.newTransaction,
    AppRoutes.categories,
    AppRoutes.incomeSources,
    AppRoutes.changePassword,
    AppRoutes.budgets,
    AppRoutes.goals,
    AppRoutes.more,
    AppRoutes.termsUpdate,
    AppRoutes.deleteAccount,
  ];

  /// Where the app ends up from [location].
  String destination(SessionState session, String location) =>
      redirectFor(session, location) ?? location;

  test('while the session is checked, only the start-up screen shows', () {
    for (final session in const [
      SessionRestoring(),
      SessionRestoreFailed('offline'),
    ]) {
      for (final location in allLocations) {
        expect(destination(session, location), AppRoutes.starting);
      }
    }
  });

  test('signed out: welcome, login and registration only', () {
    const signedOutScreens = {
      AppRoutes.welcome,
      AppRoutes.login,
      AppRoutes.register,
    };
    for (final location in allLocations) {
      expect(
        destination(const SignedOut(), location),
        signedOutScreens.contains(location) ? location : AppRoutes.welcome,
        reason: location,
      );
    }
  });

  test('signed in but not onboarded: onboarding only', () {
    for (final location in allLocations) {
      expect(
        destination(SignedIn(user(onboarded: false)), location),
        AppRoutes.onboarding,
      );
    }
  });

  test(
    'onboarded: the screens under /home only; /home shows the dashboard',
    () {
      final session = SignedIn(user(onboarded: true));
      for (final location in allLocations) {
        final underHome = location.startsWith('${AppRoutes.home}/');
        expect(
          destination(session, location),
          underHome ? location : AppRoutes.dashboard,
          reason: location,
        );
      }
      expect(
        destination(session, AppRoutes.transaction('abc')),
        AppRoutes.transaction('abc'),
      );
    },
  );

  test('without the current terms: only accepting them or deleting', () {
    final session = SignedIn(user(onboarded: true, termsAccepted: false));
    for (final location in allLocations) {
      final allowed = {AppRoutes.termsUpdate, AppRoutes.deleteAccount};
      expect(
        destination(session, location),
        allowed.contains(location) ? location : AppRoutes.termsUpdate,
        reason: location,
      );
    }
  });

  test('the terms and privacy notice can be read in any state', () {
    for (final session in [
      const SignedOut(),
      SignedIn(user(onboarded: false)),
      SignedIn(user(onboarded: true, termsAccepted: false)),
    ]) {
      for (final location in [AppRoutes.terms, AppRoutes.privacy]) {
        expect(destination(session, location), location);
      }
    }
  });
}
