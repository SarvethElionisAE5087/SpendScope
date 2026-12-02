import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:spendscope_app/core/network/api_client.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/storage/token_store.dart';

/// An access token and refresh token issued together by the backend.
class TokenPair {
  const TokenPair({required this.accessToken, required this.refreshToken});

  factory TokenPair.fromJson(Map<String, dynamic> json) => TokenPair(
    accessToken: json['access_token'] as String,
    refreshToken: json['refresh_token'] as String,
  );

  final String accessToken;
  final String refreshToken;
}

/// Holds the session's tokens and renews them (docs/ARCHITECTURE.md §6).
///
/// The access token (valid 15 minutes) is kept in memory only. The refresh
/// token (valid up to 30 days, rotated on every use) is kept in the
/// [TokenStore]. Never log either of them.
class TokenManager {
  TokenManager({required Dio publicDio, required this._store})
    : _dio = publicDio;

  final Dio _dio;
  final TokenStore _store;
  final StreamController<void> _sessionEnded =
      StreamController<void>.broadcast();

  String? _accessToken;
  Future<bool>? _refreshInFlight;

  String? get accessToken => _accessToken;

  /// Fires when the backend rejects the refresh token, for example because it
  /// expired or the session was signed out on another device. The stored
  /// tokens are already deleted when this fires.
  Stream<void> get sessionEnded => _sessionEnded.stream;

  Future<void> save(TokenPair tokens) async {
    _accessToken = tokens.accessToken;
    await _store.writeRefreshToken(tokens.refreshToken);
  }

  Future<void> clear() async {
    _accessToken = null;
    await _store.deleteRefreshToken();
  }

  /// Exchanges the stored refresh token for a new pair.
  ///
  /// Returns false when there is no session to renew: no stored token, or the
  /// backend rejected it (the stored token is then deleted). Throws an
  /// [ApiException] for network or server errors and keeps the stored token,
  /// so a later attempt can still succeed.
  ///
  /// Concurrent callers share one request. This matters because each refresh
  /// token works once: two parallel refreshes with the same token would look
  /// like token theft to the backend and sign the user out.
  Future<bool> refresh() => _refreshInFlight ??= _refresh().whenComplete(
    () => _refreshInFlight = null,
  );

  Future<bool> _refresh() async {
    final stored = await _store.readRefreshToken();
    if (stored == null) {
      _accessToken = null;
      return false;
    }
    try {
      final response = await _dio.post<Map<String, dynamic>>(
        'auth/refresh',
        data: {'refresh_token': stored},
      );
      await save(TokenPair.fromJson(response.data!));
      return true;
    } on DioException catch (error) {
      final apiError = ApiException.fromDio(error);
      final status = apiError.status;
      if (status == 401 || status == 422) {
        await clear();
        _sessionEnded.add(null);
        return false;
      }
      throw apiError;
    }
  }

  void dispose() => unawaited(_sessionEnded.close());
}

final tokenManagerProvider = Provider<TokenManager>((ref) {
  final manager = TokenManager(
    publicDio: ref.watch(dioProvider),
    store: ref.watch(tokenStoreProvider),
  );
  ref.onDispose(manager.dispose);
  return manager;
});
