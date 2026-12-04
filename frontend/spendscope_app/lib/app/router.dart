import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/home_shell.dart';
import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/features/auth/presentation/change_password_screen.dart';
import 'package:spendscope_app/features/auth/presentation/login_screen.dart';
import 'package:spendscope_app/features/auth/presentation/registration_screen.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';
import 'package:spendscope_app/features/auth/presentation/startup_screen.dart';
import 'package:spendscope_app/features/categories/presentation/categories_screen.dart';
import 'package:spendscope_app/features/income_sources/presentation/income_sources_screen.dart';
import 'package:spendscope_app/features/onboarding/presentation/onboarding_screen.dart';
import 'package:spendscope_app/features/transactions/presentation/transaction_form_screen.dart';
import 'package:spendscope_app/features/transactions/presentation/transactions_screen.dart';
import 'package:spendscope_app/features/welcome/presentation/welcome_screen.dart';

const Set<String> _signedOutLocations = {
  AppRoutes.welcome,
  AppRoutes.login,
  AppRoutes.register,
};

/// Which location the app must show for [session], or null to stay at
/// [location]. This is the app's only access control for screens: signed-out
/// users cannot reach signed-in screens, and the reverse.
String? redirectFor(SessionState session, String location) {
  switch (session) {
    case SessionRestoring() || SessionRestoreFailed():
      return location == AppRoutes.starting ? null : AppRoutes.starting;
    case SignedOut():
      return _signedOutLocations.contains(location) ? null : AppRoutes.welcome;
    case SignedIn(:final user) when !user.onboardingCompleted:
      return location == AppRoutes.onboarding ? null : AppRoutes.onboarding;
    case SignedIn():
      // Everything under /home; /home itself shows the transactions.
      return location.startsWith('${AppRoutes.home}/')
          ? null
          : AppRoutes.transactions;
  }
}

final routerProvider = Provider<GoRouter>((ref) {
  // Re-runs the redirect whenever the user signs in or out.
  final session = ValueNotifier<SessionState>(
    ref.read(sessionControllerProvider),
  );
  ref.listen(sessionControllerProvider, (_, next) => session.value = next);

  final router = GoRouter(
    initialLocation: AppRoutes.welcome,
    refreshListenable: session,
    redirect: (context, state) =>
        redirectFor(session.value, state.matchedLocation),
    routes: [
      GoRoute(
        path: AppRoutes.welcome,
        builder: (context, state) => const WelcomeScreen(),
        // Nested so that Welcome stays underneath and Back returns to it.
        routes: [
          GoRoute(
            path: 'login',
            builder: (context, state) => const LoginScreen(),
          ),
          GoRoute(
            path: 'register',
            builder: (context, state) => const RegistrationScreen(),
          ),
        ],
      ),
      GoRoute(
        path: AppRoutes.starting,
        builder: (context, state) => const StartupScreen(),
      ),
      GoRoute(
        path: AppRoutes.onboarding,
        builder: (context, state) => const OnboardingScreen(),
      ),
      // Full-screen pages above the sections.
      GoRoute(
        path: AppRoutes.changePassword,
        builder: (context, state) => const ChangePasswordScreen(),
      ),
      GoRoute(
        path: AppRoutes.newTransaction,
        builder: (context, state) => const TransactionFormScreen(),
      ),
      GoRoute(
        path: '${AppRoutes.transactions}/:id',
        builder: (context, state) =>
            TransactionFormScreen(transactionId: state.pathParameters['id']),
      ),
      // The sections, with bottom navigation or a navigation rail.
      ShellRoute(
        builder: (context, state, child) =>
            HomeShell(location: state.matchedLocation, child: child),
        routes: [
          GoRoute(
            path: AppRoutes.transactions,
            builder: (context, state) => const TransactionsScreen(),
          ),
          GoRoute(
            path: AppRoutes.categories,
            builder: (context, state) => const CategoriesScreen(),
          ),
          GoRoute(
            path: AppRoutes.incomeSources,
            builder: (context, state) => const IncomeSourcesScreen(),
          ),
        ],
      ),
    ],
  );
  ref.onDispose(() {
    router.dispose();
    session.dispose();
  });
  return router;
});
