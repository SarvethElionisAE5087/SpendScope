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

  /// Asks a signed-in account to accept the current terms (T-407).
  static const String termsUpdate = '/terms-update';

  /// The legal documents: readable signed in or out (T-407).
  static const String legal = '/legal';
  static const String terms = '/legal/terms';
  static const String privacy = '/legal/privacy';

  /// Every signed-in screen after onboarding lives under this prefix; `/home`
  /// itself shows the dashboard.
  static const String home = '/home';
  static const String dashboard = '/home/dashboard';
  static const String transactions = '/home/transactions';
  static const String newTransaction = '/home/transactions/new';

  /// Scan a receipt or UPI screenshot (T-510); `extra` may be a `ScanStart`.
  static const String scanReceipt = '/home/transactions/scan';
  static const String categories = '/home/categories';
  static const String incomeSources = '/home/income-sources';
  static const String changePassword = '/home/change-password';
  static const String budgets = '/home/budgets';
  static const String goals = '/home/goals';
  static const String more = '/home/more';
  static const String deleteAccount = '/home/delete-account';

  /// The AI assistant (T-517): the chats, or how to turn it on.
  static const String assistant = '/home/assistant';
  static const String assistantConsent = '/home/assistant/consent';
  static const String newChat = '/home/assistant/new';

  static String transaction(String id) => '/home/transactions/$id';

  /// Check a scanned receipt before it is saved as a transaction.
  static String receiptReview(String id) => '/home/receipts/$id';
  static String goal(String id) => '/home/goals/$id';
  static String chat(String id) => '/home/assistant/$id';

  /// Check and save a transaction the assistant drafted; `extra` is the
  /// `AssistantDraft`.
  static String reviewDraft(String id) => '/home/assistant/drafts/$id';
}
