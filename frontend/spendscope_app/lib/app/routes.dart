/// Route locations. Screens navigate with these, for example
/// `context.go(AppRoutes.login)`.
abstract final class AppRoutes {
  // Signed out.
  static const String welcome = '/';
  static const String login = '/login';
  static const String register = '/register';

  // While the saved session is checked at start-up.
  static const String starting = '/starting';

  // Signed in.
  static const String onboarding = '/onboarding';

  /// Every signed-in screen after onboarding lives under this prefix; `/home`
  /// itself shows the transactions.
  static const String home = '/home';
  static const String transactions = '/home/transactions';
  static const String newTransaction = '/home/transactions/new';
  static const String categories = '/home/categories';
  static const String incomeSources = '/home/income-sources';
  static const String changePassword = '/home/change-password';

  static String transaction(String id) => '/home/transactions/$id';
}
