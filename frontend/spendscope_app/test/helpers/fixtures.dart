import 'package:spendscope_app/core/storage/token_store.dart';

import 'fake_backend.dart';

/// Response bodies shaped like the real backend's
/// (docs/API_DOCUMENTATION.md §3.1 to §3.5). No real credentials.

Map<String, dynamic> userJson({
  bool onboardingCompleted = false,
  String displayName = 'Asha',
  String email = 'asha@example.test',
}) => {
  'id': '0193a1b2-7c4e-7d10-9b8a-5f6e2c1d3a40',
  'email': email,
  'display_name': displayName,
  'email_verified': false,
  'onboarding_completed': onboardingCompleted,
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

Map<String, dynamic> meJson({bool onboardingCompleted = false}) => {
  ...userJson(onboardingCompleted: onboardingCompleted),
  'profile': profileJson(),
};

/// A saved session that the backend accepts: the app opens signed in.
({FakeBackend backend, TokenStore store}) savedSession({
  bool onboardingCompleted = true,
}) {
  final backend = FakeBackend()
    ..reply('POST', 'auth/refresh', 200, tokensJson(2))
    ..reply(
      'GET',
      'users/me',
      200,
      meJson(onboardingCompleted: onboardingCompleted),
    )
    ..reply('GET', 'users/me/profile', 200, profileJson());
  return (backend: backend, store: InMemoryTokenStore('rt_saved'));
}
