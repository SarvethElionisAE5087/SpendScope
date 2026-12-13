import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:spendscope_app/core/auth/token_manager.dart';
import 'package:spendscope_app/core/network/api_client.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/network/auth_interceptor.dart';
import 'package:spendscope_app/features/auth/data/account_user.dart';

/// The terms of use and privacy notice version the user accepts at
/// registration. Stored by the backend as the consent record (DPDP Act).
///
/// Both documents (docs/legal, bundled in assets/legal) state this version,
/// which must equal the backend's `CURRENT_TERMS_VERSION`. 2026-12-13: the
/// Privacy Notice names Google's Gemini API and processing outside India.
const String currentTermsVersion = '2026-12-13';

/// Result of a successful registration or login.
class AuthResult {
  const AuthResult({required this.user, required this.tokens});

  factory AuthResult.fromJson(Map<String, dynamic> json) => AuthResult(
    user: AccountUser.fromJson(json['user'] as Map<String, dynamic>),
    tokens: TokenPair.fromJson(json['tokens'] as Map<String, dynamic>),
  );

  final AccountUser user;
  final TokenPair tokens;
}

/// Calls the backend's `/auth` endpoints and `GET /users/me`.
///
/// Every method throws [ApiException] on failure.
class AuthApi {
  AuthApi({required Dio publicDio, required Dio authorizedDio})
    : _public = publicDio,
      _authorized = authorizedDio;

  final Dio _public;
  final Dio _authorized;

  Future<AuthResult> register({
    required String email,
    required String password,
    required String displayName,
  }) => _authResult(
    _public.post<Map<String, dynamic>>(
      'auth/register',
      data: {
        'email': email,
        'password': password,
        'display_name': displayName,
        'device_name': deviceName,
        'accepted_terms_version': currentTermsVersion,
        'confirmed_adult': true,
      },
    ),
  );

  Future<AuthResult> login({required String email, required String password}) =>
      _authResult(
        _public.post<Map<String, dynamic>>(
          'auth/login',
          data: {
            'email': email,
            'password': password,
            'device_name': deviceName,
          },
        ),
      );

  /// Ends this device's session on the backend.
  Future<void> logout() => _call(() => _authorized.post<void>('auth/logout'));

  /// Changes the password. The backend signs out every other device; this one
  /// stays signed in (T-110).
  Future<void> changePassword({
    required String currentPassword,
    required String newPassword,
  }) => _call(
    () => _authorized.post<void>(
      'auth/change-password',
      data: {'current_password': currentPassword, 'new_password': newPassword},
    ),
  );

  /// Accepts the current terms and privacy notice and confirms the user is
  /// 18 or older (T-407).
  Future<AccountUser> acceptTerms() async {
    final response = await _call(
      () => _authorized.post<Map<String, dynamic>>(
        'users/me/terms',
        data: {'version': currentTermsVersion, 'confirmed_adult': true},
      ),
    );
    return AccountUser.fromJson(response.data!);
  }

  Future<AccountUser> currentUser() async {
    final response = await _call(
      () => _authorized.get<Map<String, dynamic>>('users/me'),
    );
    return AccountUser.fromJson(response.data!);
  }

  /// Shown to the user when they review their signed-in devices.
  static String get deviceName => switch (defaultTargetPlatform) {
    TargetPlatform.android => 'SpendScope for Android',
    TargetPlatform.windows => 'SpendScope for Windows',
    _ => 'SpendScope',
  };

  Future<AuthResult> _authResult(
    Future<Response<Map<String, dynamic>>> request,
  ) async {
    final response = await _call(() => request);
    return AuthResult.fromJson(response.data!);
  }

  static Future<T> _call<T>(Future<T> Function() request) async {
    try {
      return await request();
    } on DioException catch (error) {
      throw ApiException.fromDio(error);
    }
  }
}

final authApiProvider = Provider<AuthApi>(
  (ref) => AuthApi(
    publicDio: ref.watch(dioProvider),
    authorizedDio: ref.watch(authorizedDioProvider),
  ),
);
