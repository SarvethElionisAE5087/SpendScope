import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// Where the refresh token is kept between app launches.
///
/// Only the refresh token is stored. The access token lives in memory and is
/// obtained again with the refresh token after a restart (docs/SECURITY.md §5).
abstract interface class TokenStore {
  Future<String?> readRefreshToken();
  Future<void> writeRefreshToken(String token);
  Future<void> deleteRefreshToken();
}

/// [TokenStore] backed by `flutter_secure_storage`.
///
/// Android: encrypted with AES-GCM under a key held in the Android Keystore.
/// Windows: encrypted with AES-GCM under a key held in Windows Credential
/// Manager, readable by the same Windows user only. Never use
/// SharedPreferences or plain files for tokens.
class SecureTokenStore implements TokenStore {
  SecureTokenStore([FlutterSecureStorage? storage])
    : _storage = storage ?? const FlutterSecureStorage();

  static const String _refreshTokenKey = 'spendscope.refresh_token';

  final FlutterSecureStorage _storage;

  @override
  Future<String?> readRefreshToken() async {
    try {
      return await _storage.read(key: _refreshTokenKey);
    } on PlatformException {
      // Unreadable, for example after the encryption key was lost: treat it as
      // signed out. The user signs in again and a new token is stored.
      await deleteRefreshToken();
      return null;
    }
  }

  @override
  Future<void> writeRefreshToken(String token) =>
      _storage.write(key: _refreshTokenKey, value: token);

  @override
  Future<void> deleteRefreshToken() async {
    try {
      await _storage.delete(key: _refreshTokenKey);
    } on PlatformException {
      // Nothing more can be done; a later write replaces the value.
    }
  }
}

final tokenStoreProvider = Provider<TokenStore>((ref) => SecureTokenStore());
