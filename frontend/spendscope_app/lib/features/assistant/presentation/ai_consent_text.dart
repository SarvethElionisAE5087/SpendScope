/// What the user agrees to when turning the AI assistant on (T-517).
///
/// The server stores the [version] the user agreed to and asks for its own
/// current version (`CURRENT_AI_CONSENT_VERSION` in backend/app/core/legal.py).
/// Any change to this text needs a new version on both sides, and the
/// assistant then stays off until the user agrees again (SECURITY.md §10).
/// It must match the Privacy Notice, §3 "AI assistant".
abstract final class AiConsentText {
  static const String version = '2026-12';

  static const String purpose =
      'The assistant answers questions about your own spending, budgets and '
      'savings goals. To answer, SpendScope sends the data below to an AI '
      'provider, named in the Privacy Notice. The provider may not use it to '
      'train its models.';

  static const List<String> shared = [
    'Your questions, with the earlier questions and answers of the same chat',
    'Totals the assistant looks up for a period: income, spending, savings '
        'rate and spending by category',
    'Your budgets and savings goals: their names, amounts and dates',
    "Today's date, your time zone and your currency",
  ];

  static const List<String> neverShared = [
    'Notes on your transactions and goal contributions',
    'Single transactions, merchants and payees',
    'Your name, email, date of birth and password',
    'Receipt and UPI screenshot images, and the text read from them',
  ];

  static const List<String> kept = [
    'Chats are kept for 180 days, or until you delete them.',
    'Turning the assistant off deletes all your chats at once.',
    'For the daily question limit, the time and size of each question (not '
        'its text) are kept for 30 days.',
  ];

  static const String advice =
      'Answers can be wrong, and they are information, not financial advice.';
}
