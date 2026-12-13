import 'package:spendscope_app/core/storage/token_store.dart';
import 'package:spendscope_app/features/assistant/presentation/ai_consent_text.dart';

import 'fake_backend.dart';

/// Response bodies shaped like the real backend's
/// (docs/API_DOCUMENTATION.md §3.1 to §3.5). No real credentials.

Map<String, dynamic> userJson({
  bool onboardingCompleted = false,
  String displayName = 'Asha',
  String email = 'asha@example.test',
  bool acceptedCurrentTerms = true,
}) => {
  'id': '0193a1b2-7c4e-7d10-9b8a-5f6e2c1d3a40',
  'email': email,
  'display_name': displayName,
  'email_verified': false,
  'onboarding_completed': onboardingCompleted,
  'accepted_current_terms': acceptedCurrentTerms,
  'created_at': '2026-12-02T10:15:00Z',
};

Map<String, dynamic> tokensJson([int number = 1]) => {
  'token_type': 'Bearer',
  'access_token': 'access-$number',
  'expires_in': 900,
  'refresh_token': 'rt_test-refresh-$number',
  'refresh_expires_in': 2592000,
};

Map<String, dynamic> authResponseJson({bool onboardingCompleted = false}) => {
  'user': userJson(onboardingCompleted: onboardingCompleted),
  'tokens': tokensJson(),
};

Map<String, dynamic> profileJson({
  String baseCurrency = 'INR',
  String timeZone = 'Asia/Kolkata',
  String locale = 'en-IN',
  String? occupation,
}) => {
  'base_currency': baseCurrency,
  'time_zone': timeZone,
  'locale': locale,
  'first_name': null,
  'last_name': null,
  'date_of_birth': null,
  'country_code': null,
  'occupation': occupation,
  'employment_type': null,
  'household_size': null,
  'dependents': null,
  'financial_goals_note': null,
  'ai_assistant_enabled': false,
};

Map<String, dynamic> meJson({
  bool onboardingCompleted = false,
  bool acceptedCurrentTerms = true,
}) => {
  ...userJson(
    onboardingCompleted: onboardingCompleted,
    acceptedCurrentTerms: acceptedCurrentTerms,
  ),
  'profile': profileJson(),
};

Map<String, dynamic> categoryJson({
  required String id,
  required String name,
  String kind = 'expense',
  String? parentId,
  bool archived = false,
  String? icon,
  String? color,
}) => {
  'id': id,
  'name': name,
  'kind': kind,
  'parent_id': parentId,
  'icon': icon,
  'color': color,
  'is_default': false,
  'is_archived': archived,
  'sort_order': 0,
};

Map<String, dynamic> incomeSourceJson({
  required String id,
  required String name,
  String kind = 'salary',
  String? expectedAmount,
  String? frequency,
  int? payDay,
  bool active = true,
}) => {
  'id': id,
  'name': name,
  'kind': kind,
  'expected_amount': expectedAmount,
  'expected_frequency': frequency,
  'pay_day': payDay,
  'is_active': active,
};

Map<String, dynamic> transactionJson({
  required String id,
  String type = 'expense',
  String amount = '450.00',
  String occurredOn = '2026-11-29',
  Map<String, dynamic>? category,
  Map<String, dynamic>? incomeSource,
  String? merchant,
  String? note,
  String? paymentMethod,
}) => {
  'id': id,
  'type': type,
  'amount': amount,
  'currency': 'INR',
  'occurred_on': occurredOn,
  'category': category,
  'income_source': incomeSource,
  'merchant': merchant,
  'note': note,
  'payment_method': paymentMethod,
  'source': 'manual',
  'recurring_rule_id': null,
  'created_at': '2026-11-29T10:00:00Z',
  'updated_at': '2026-11-29T10:00:00Z',
};

Map<String, dynamic> pageJson(
  List<Map<String, dynamic>> items, {
  String? nextCursor,
  String income = '0.00',
  String expense = '0.00',
}) => {
  'items': items,
  'next_cursor': nextCursor,
  'totals': {'income': income, 'expense': expense},
};

/// `GET /analytics/dashboard` for December 2026.
Map<String, dynamic> dashboardJson({
  String income = '0.00',
  String expense = '0.00',
  String? savingsRate,
  List<Map<String, dynamic>> byCategory = const [],
  Map<String, int> budgets = const {'on_track': 0, 'warning': 0, 'exceeded': 0},
  List<Map<String, dynamic>> goals = const [],
  List<Map<String, dynamic>> recent = const [],
}) => {
  'month': '2026-12',
  'currency': 'INR',
  'income_total': income,
  'expense_total': expense,
  'net': '0.00',
  'savings_rate_percent': savingsRate,
  'by_category': byCategory,
  'budgets': budgets,
  'goals': goals,
  'recent_transactions': recent,
};

/// `GET /analytics/trend`: six months without activity.
Map<String, dynamic> trendJson() => {
  'months': [
    for (final month in ['07', '08', '09', '10', '11', '12'])
      {'month': '2026-$month', 'income': '0.00', 'expense': '0.00'},
  ],
};

/// A savings goal as `GET /goals` returns it.
Map<String, dynamic> goalJson({
  String id = 'g1',
  String name = 'Emergency fund',
  String target = '100000.00',
  String saved = '0.00',
  String percent = '0.00',
  String status = 'active',
}) => {
  'id': id,
  'name': name,
  'target_amount': target,
  'currency': 'INR',
  'target_date': null,
  'icon': null,
  'color': null,
  'status': status,
  'achieved_at': null,
  'saved': saved,
  'remaining': target,
  'percent': percent,
};

/// The AI assistant's consent state as `GET /assistant/consent` returns it.
Map<String, dynamic> aiConsentJson({
  bool enabled = false,
  String? version,
  String current = AiConsentText.version,
}) => {
  'enabled': enabled,
  'consent_version': version ?? (enabled ? current : null),
  'consented_at': version != null || enabled ? '2026-12-09T04:30:00Z' : null,
  'current_version': current,
};

Map<String, dynamic> aiUsageJson({int asked = 0, int limit = 30}) => {
  'questions_today': asked,
  'daily_limit': limit,
};

/// An assistant conversation, without its messages.
Map<String, dynamic> conversationJson({
  String id = 'c1',
  String? title = 'How much did I spend on food?',
}) => {
  'id': id,
  'title': title,
  'created_at': '2026-12-09T04:30:00Z',
  'last_message_at': '2026-12-09T04:31:00Z',
};

Map<String, dynamic> chatMessageJson({
  required String id,
  required String role,
  required String content,
  List<Map<String, dynamic>> sources = const [],
  List<Map<String, dynamic>> drafts = const [],
}) => {
  'id': id,
  'role': role,
  'content': content,
  'created_at': '2026-12-09T04:31:00Z',
  'sources': sources,
  'drafts': drafts,
};

/// A transaction the assistant drafted, as an answer's `drafts` list holds it.
Map<String, dynamic> draftJson({
  String id = 'd1',
  String type = 'expense',
  String amount = '450.00',
  String occurredOn = '2026-12-08',
  Map<String, dynamic>? category,
  String? merchant = 'Fresh Mart',
  String status = 'proposed',
  String? transactionId,
}) => {
  'id': id,
  'type': type,
  'amount': amount,
  'currency': 'INR',
  'occurred_on': occurredOn,
  'category': category == null
      ? null
      : {
          'id': category['id'],
          'name': category['name'],
          'icon': category['icon'],
          'color': category['color'],
        },
  'merchant': merchant,
  'status': status,
  'transaction_id': transactionId,
};

/// Empty lists for the signed-in screens, so they load without errors.
void replyWithEmptyHome(FakeBackend backend) => backend
  ..reply('GET', 'users/me/profile', 200, profileJson())
  ..reply('GET', 'transactions', 200, pageJson([]))
  ..reply('GET', 'categories', 200, {'items': <Object>[]})
  ..reply('GET', 'income-sources', 200, {'items': <Object>[]})
  ..reply('GET', 'analytics/dashboard', 200, dashboardJson())
  ..reply('GET', 'analytics/trend', 200, trendJson())
  ..reply('GET', 'budgets', 200, {
    'month': '2026-12',
    'items': <Object>[],
    'overall': null,
  })
  ..reply('GET', 'goals', 200, {'items': <Object>[]});

/// A saved session that the backend accepts: the app opens signed in.
({FakeBackend backend, TokenStore store}) savedSession({
  bool onboardingCompleted = true,
  bool acceptedCurrentTerms = true,
}) {
  final backend = FakeBackend()
    ..reply('POST', 'auth/refresh', 200, tokensJson(2))
    ..reply(
      'GET',
      'users/me',
      200,
      meJson(
        onboardingCompleted: onboardingCompleted,
        acceptedCurrentTerms: acceptedCurrentTerms,
      ),
    );
  replyWithEmptyHome(backend);
  return (backend: backend, store: InMemoryTokenStore('rt_saved'));
}
