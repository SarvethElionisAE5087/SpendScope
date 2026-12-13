import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/home_shell.dart';
import 'package:spendscope_app/app/more_screen.dart';
import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/features/account/presentation/delete_account_screen.dart';
import 'package:spendscope_app/features/assistant/data/assistant_api.dart';
import 'package:spendscope_app/features/assistant/presentation/assistant_consent_screen.dart';
import 'package:spendscope_app/features/assistant/presentation/assistant_screen.dart';
import 'package:spendscope_app/features/assistant/presentation/chat_screen.dart';
import 'package:spendscope_app/features/legal/presentation/legal_document_screen.dart';
import 'package:spendscope_app/features/legal/presentation/terms_update_screen.dart';
import 'package:spendscope_app/features/auth/presentation/change_password_screen.dart';
import 'package:spendscope_app/features/auth/presentation/login_screen.dart';
import 'package:spendscope_app/features/auth/presentation/registration_screen.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';
import 'package:spendscope_app/features/auth/presentation/startup_screen.dart';
import 'package:spendscope_app/features/budgets/presentation/budgets_screen.dart';
import 'package:spendscope_app/features/categories/presentation/categories_screen.dart';
import 'package:spendscope_app/features/dashboard/presentation/dashboard_screen.dart';
import 'package:spendscope_app/features/goals/presentation/goal_detail_screen.dart';
import 'package:spendscope_app/features/goals/presentation/goals_screen.dart';
import 'package:spendscope_app/features/income_sources/presentation/income_sources_screen.dart';
import 'package:spendscope_app/features/onboarding/presentation/onboarding_screen.dart';
import 'package:spendscope_app/features/receipts/presentation/scan_receipt_screen.dart';
import 'package:spendscope_app/features/receipts/presentation/shared_image_listener.dart';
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
  // The terms and privacy notice can be read at any time.
  if (location.startsWith('${AppRoutes.legal}/')) {
    return null;
  }
  switch (session) {
    case SessionRestoring() || SessionRestoreFailed():
      return location == AppRoutes.starting ? null : AppRoutes.starting;
    case SignedOut():
      return _signedOutLocations.contains(location) ? null : AppRoutes.welcome;
    case SignedIn(:final user) when !user.acceptedCurrentTerms:
      // Until the current terms are accepted: only accepting, or deleting
      // the account instead (Terms of Use §10).
      return location == AppRoutes.termsUpdate ||
              location == AppRoutes.deleteAccount
          ? null
          : AppRoutes.termsUpdate;
    case SignedIn(:final user) when !user.onboardingCompleted:
      return location == AppRoutes.onboarding ? null : AppRoutes.onboarding;
    case SignedIn():
      // Everything under /home; /home itself shows the dashboard.
      return location.startsWith('${AppRoutes.home}/')
          ? null
          : AppRoutes.dashboard;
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
        path: AppRoutes.deleteAccount,
        builder: (context, state) => const DeleteAccountScreen(),
      ),
      GoRoute(
        path: AppRoutes.termsUpdate,
        builder: (context, state) => const TermsUpdateScreen(),
      ),
      for (final document in LegalDocument.values)
        GoRoute(
          path: document.route,
          builder: (context, state) => LegalDocumentScreen(document: document),
        ),
      GoRoute(
        path: AppRoutes.newTransaction,
        builder: (context, state) => const TransactionFormScreen(),
      ),
      // Before ':id', so "scan" is not taken for a transaction ID.
      GoRoute(
        path: AppRoutes.scanReceipt,
        builder: (context, state) => ScanReceiptScreen(
          start: state.extra is ScanStart ? state.extra! as ScanStart : null,
        ),
      ),
      GoRoute(
        path: '/home/receipts/:id',
        builder: (context, state) =>
            TransactionFormScreen(receiptId: state.pathParameters['id']),
      ),
      GoRoute(
        path: '${AppRoutes.transactions}/:id',
        builder: (context, state) =>
            TransactionFormScreen(transactionId: state.pathParameters['id']),
      ),
      GoRoute(
        path: '${AppRoutes.goals}/:id',
        builder: (context, state) =>
            GoalDetailScreen(goalId: state.pathParameters['id']!),
      ),
      // Before ':id', so "consent" and "new" are not taken for chat IDs.
      GoRoute(
        path: AppRoutes.assistantConsent,
        builder: (context, state) => const AssistantConsentScreen(),
      ),
      GoRoute(
        path: AppRoutes.newChat,
        builder: (context, state) => const ChatScreen(),
      ),
      // Opened from a draft card, which passes the draft; without it (for
      // example after the app restarted) there is nothing to check.
      GoRoute(
        path: '${AppRoutes.assistant}/drafts/:id',
        redirect: (context, state) =>
            state.extra is AssistantDraft ? null : AppRoutes.assistant,
        builder: (context, state) =>
            TransactionFormScreen(draft: state.extra! as AssistantDraft),
      ),
      GoRoute(
        path: '${AppRoutes.assistant}/:id',
        builder: (context, state) =>
            ChatScreen(conversationId: state.pathParameters['id']),
      ),
      // The sections, with bottom navigation or a navigation rail.
      ShellRoute(
        builder: (context, state, child) => SharedImageOpener(
          // An image shared to SpendScope opens straight in the scanner.
          onImage: (context, path) =>
              context.go(AppRoutes.scanReceipt, extra: ScanSharedFile(path)),
          child: HomeShell(location: state.matchedLocation, child: child),
        ),
        routes: [
          GoRoute(
            path: AppRoutes.dashboard,
            builder: (context, state) => const DashboardScreen(),
          ),
          GoRoute(
            path: AppRoutes.transactions,
            builder: (context, state) => const TransactionsScreen(),
          ),
          GoRoute(
            path: AppRoutes.budgets,
            builder: (context, state) => const BudgetsScreen(),
          ),
          GoRoute(
            path: AppRoutes.goals,
            builder: (context, state) => const GoalsScreen(),
          ),
          GoRoute(
            path: AppRoutes.more,
            builder: (context, state) => const MoreScreen(),
          ),
          GoRoute(
            path: AppRoutes.categories,
            builder: (context, state) => const CategoriesScreen(),
          ),
          GoRoute(
            path: AppRoutes.incomeSources,
            builder: (context, state) => const IncomeSourcesScreen(),
          ),
          GoRoute(
            path: AppRoutes.assistant,
            builder: (context, state) => const AssistantScreen(),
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
