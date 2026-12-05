import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:spendscope_app/core/auth/token_manager.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/features/auth/data/account_user.dart';
import 'package:spendscope_app/features/auth/data/auth_api.dart';

/// Who is signed in. The router chooses the screen from this.
sealed class SessionState {
  const SessionState();
}

/// The app has just started and is checking for a saved session.
final class SessionRestoring extends SessionState {
  const SessionRestoring();
}

/// A saved session exists but could not be checked, usually because there is
/// no connection. The saved session is kept; the user can retry.
final class SessionRestoreFailed extends SessionState {
  const SessionRestoreFailed(this.message);

  final String message;
}

final class SignedOut extends SessionState {
  const SignedOut({this.notice});

  /// Why the user was signed out, if it was not their own choice.
  final String? notice;
}

final class SignedIn extends SessionState {
  const SignedIn(this.user);

  final AccountUser user;
}

/// Signs the user in and out and restores the saved session at start-up.
class SessionController extends Notifier<SessionState> {
  static const String sessionEndedNotice =
      'Your session has ended. Please log in again.';

  @override
  SessionState build() {
    final subscription = ref
        .watch(tokenManagerProvider)
        .sessionEnded
        .listen((_) => _onSessionEnded());
    ref.onDispose(subscription.cancel);
    unawaited(Future.microtask(_restore));
    return const SessionRestoring();
  }

  AuthApi get _api => ref.read(authApiProvider);
  TokenManager get _tokens => ref.read(tokenManagerProvider);

  /// Tries the saved session again after [SessionRestoreFailed].
  Future<void> retryRestore() async {
    state = const SessionRestoring();
    await _restore();
  }

  /// Throws [ApiException] if the backend rejects the credentials.
  Future<void> logIn({required String email, required String password}) async {
    final result = await _api.login(email: email, password: password);
    await _tokens.save(result.tokens);
    if (ref.mounted) {
      state = SignedIn(result.user);
    }
  }

  /// Throws [ApiException] if the backend rejects the registration.
  Future<void> register({
    required String email,
    required String password,
    required String displayName,
  }) async {
    final result = await _api.register(
      email: email,
      password: password,
      displayName: displayName,
    );
    await _tokens.save(result.tokens);
    if (ref.mounted) {
      state = SignedIn(result.user);
    }
  }

  /// Signs out on the backend if possible, and always on this device.
  Future<void> logOut() async {
    try {
      await _api.logout();
    } on ApiException {
      // Offline or already signed out: the session expires on its own; this
      // device forgets its tokens either way.
    }
    await _tokens.clear();
    if (ref.mounted) {
      state = const SignedOut();
    }
  }

  /// Forgets the session on this device only, for example after the account
  /// was deleted: the backend has already ended every session.
  Future<void> forgetSession() async {
    await _tokens.clear();
    if (ref.mounted) {
      state = const SignedOut();
    }
  }

  /// Replaces the signed-in account details, for example after onboarding.
  void updateUser(AccountUser user) {
    if (state is SignedIn) {
      state = SignedIn(user);
    }
  }

  Future<void> _restore() async {
    try {
      if (!await _tokens.refresh()) {
        if (ref.mounted) {
          state = const SignedOut();
        }
        return;
      }
      final user = await _api.currentUser();
      if (ref.mounted) {
        state = SignedIn(user);
      }
    } on ApiException catch (error) {
      if (!ref.mounted) {
        return;
      }
      if (error.isUnauthorized) {
        await _tokens.clear();
        state = const SignedOut();
      } else {
        state = SessionRestoreFailed(error.message);
      }
    } on Exception {
      // Anything unexpected, for example unreadable secure storage: never
      // leave the user on the loading screen.
      if (ref.mounted) {
        state = const SessionRestoreFailed(
          'Something went wrong while opening SpendScope. Please try again.',
        );
      }
    }
  }

  void _onSessionEnded() {
    if (state is SignedIn) {
      state = const SignedOut(notice: sessionEndedNotice);
    }
  }
}

final sessionControllerProvider =
    NotifierProvider<SessionController, SessionState>(SessionController.new);

/// The signed-in user's ID, or null. Changes only when a different user signs
/// in or out, so per-user data (categories, transactions, ...) reloads then and
/// one user's data is never shown to the next.
final signedInUserIdProvider = Provider<String?>((ref) {
  final session = ref.watch(sessionControllerProvider);
  return session is SignedIn ? session.user.id : null;
});
