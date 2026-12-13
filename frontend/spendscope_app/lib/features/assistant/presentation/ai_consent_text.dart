/// What the user agrees to when turning the AI assistant on (T-517).
///
/// The server stores the [version] the user agreed to and asks for its own
/// current version (`CURRENT_AI_CONSENT_VERSION` in backend/app/core/legal.py).
/// Any change to this text needs a new version on both sides, and the
/// assistant then stays off until the user agrees again (SECURITY.md §10).
/// It must match the Privacy Notice, §3 "AI assistant".
abstract final class AiConsentText {
  static const String version = '2026-12-13';

  static const String purpose =
      'The assistant answers questions about your own spending, budgets and '
      'savings goals, and drafts an expense or income when you ask it to, for '
      'you to check and save. Nothing is saved until you tap Save. To answer, '
      "SpendScope sends the data below to Google's Gemini API (model Gemini "
      '3.5 Flash-Lite), on its free tier. Google may process it outside India, '
      'and may use it to improve and develop its products and machine learning '
      "technologies. Google's human reviewers may read it, after Google "
      "separates it from SpendScope's account.";

  static const List<String> shared = [
    'Your messages, including what you ask it to log, with the earlier '
        'messages of the same chat',
    'Totals the assistant looks up for a period: income, spending, savings '
        'rate and spending by category',
    'The names of your categories, and your budgets and savings goals with '
        'their amounts and dates',
    "Today's date, your time zone and your currency",
  ];

  static const List<String> neverShared = [
    'Notes on your transactions and goal contributions',
    'Your saved transactions one by one, and their merchants and payees',
    'Your name, email, date of birth and password',
    'Receipt and UPI screenshot images, and the text read from them',
  ];

  static const List<String> kept = [
    'Chats are kept for 180 days, or until you delete them.',
    'Turning the assistant off deletes all your chats at once, with any '
        'drafts you have not saved. Saved transactions stay.',
    'For the daily question limit, the time and size of each question (not '
        'its text) are kept for 30 days.',
    'Google keeps messages for 55 days to check for misuse. Messages it uses '
        'to improve its products may be kept longer; Google does not say how '
        'long.',
  ];

  static const String advice =
      'Answers can be wrong, and they are information, not financial advice.';
}
