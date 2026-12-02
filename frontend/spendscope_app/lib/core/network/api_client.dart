import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Backend address, passed at build time without the `/api/v1` path, for
/// example `--dart-define=API_BASE_URL=http://10.0.2.2:8000` on the Android
/// emulator. Never pass secrets this way (docs/ARCHITECTURE.md §3.4).
const String apiBaseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'http://127.0.0.1:8000',
);

/// HTTP client for the SpendScope backend's `/api/v1` endpoints.
///
/// This is only a foundation: the app makes no requests yet. The auth
/// interceptor and error mapping arrive with login (T-108). Do not add a
/// logging interceptor that prints bodies; they will contain financial data.
final dioProvider = Provider<Dio>((ref) {
  final dio = Dio(
    BaseOptions(
      baseUrl: '$apiBaseUrl/api/v1/',
      connectTimeout: const Duration(seconds: 10),
      receiveTimeout: const Duration(seconds: 20),
      headers: {Headers.acceptHeader: Headers.jsonContentType},
    ),
  );
  ref.onDispose(dio.close);
  return dio;
});
