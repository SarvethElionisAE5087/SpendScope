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
  static const String home = '/home';
  static const String changePassword = '/home/change-password';
}
