import 'package:flutter_test/flutter_test.dart';

import 'package:spendscope_app/app/router.dart';
import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/features/auth/data/account_user.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';

AccountUser user({required bool onboarded}) => AccountUser(
  id: 'id',
  email: 'asha@example.test',
  displayName: 'Asha',
  emailVerified: false,
  onboardingCompleted: onboarded,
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
}
