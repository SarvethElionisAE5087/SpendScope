/// Checks run in the app before a form is sent. The backend checks again
/// (docs/SECURITY.md §7); these only give faster, friendlier feedback.
abstract final class AuthValidators {
  /// Same lengths as the backend's password policy (docs/SECURITY.md §2).
  static const int minPasswordLength = 10;
  static const int maxPasswordLength = 128;

  static final RegExp _emailShape = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');

  static String? email(String? value) {
    final email = value?.trim() ?? '';
    if (email.isEmpty) {
      return 'Enter your email address.';
    }
    if (email.length > 320 || !_emailShape.hasMatch(email)) {
      return 'Enter a valid email address, like name@example.com.';
    }
    return null;
  }

  static String? displayName(String? value) {
    final name = value?.trim() ?? '';
    if (name.isEmpty) {
      return 'Enter your name.';
    }
    if (name.length > 100) {
      return 'Use at most 100 characters.';
    }
    return null;
  }

  /// For signing in: any non-empty password may be the right one.
  static String? existingPassword(String? value) =>
      (value ?? '').isEmpty ? 'Enter your password.' : null;

  /// For choosing a password. The backend also rejects common passwords.
  static String? newPassword(String? value) {
    final length = (value ?? '').runes.length;
    if (length == 0) {
      return 'Choose a password.';
    }
    if (length < minPasswordLength) {
      return 'Use at least $minPasswordLength characters.';
    }
    if (length > maxPasswordLength) {
      return 'Use at most $maxPasswordLength characters.';
    }
    return null;
  }
}
