/// The signed-in account, as returned by the backend's auth and `/users/me`
/// endpoints (docs/API_DOCUMENTATION.md §3.1, §3.4).
class AccountUser {
  const AccountUser({
    required this.id,
    required this.email,
    required this.displayName,
    required this.emailVerified,
    required this.onboardingCompleted,
  });

  factory AccountUser.fromJson(Map<String, dynamic> json) => AccountUser(
    id: json['id'] as String,
    email: json['email'] as String,
    displayName: json['display_name'] as String,
    emailVerified: json['email_verified'] as bool,
    onboardingCompleted: json['onboarding_completed'] as bool,
  );

  final String id;
  final String email;
  final String displayName;
  final bool emailVerified;
  final bool onboardingCompleted;
}
