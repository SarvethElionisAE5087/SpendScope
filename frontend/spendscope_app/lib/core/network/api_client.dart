import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Backend address, passed at build time without the `/api/v1` path, for
/// example `--dart-define=API_BASE_URL=http://10.0.2.2:8000` on the Android
/// emulator. Never pass secrets this way (docs/ARCHITECTURE.md §3.4).
const String apiBaseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'http://127.0.0.1:8000',
);

/// Replaces the network layer in tests with a fake backend. Null in the app,
/// which then uses Dio's normal HTTP client.
final apiHttpAdapterProvider = Provider<HttpClientAdapter?>((ref) => null);

/// A Dio client for the backend's `/api/v1` endpoints.
///
/// Do not add a logging interceptor that prints headers or bodies: they
/// contain tokens, passwords and financial data.
Dio createApiDio({HttpClientAdapter? adapter}) {
  final dio = Dio(
    BaseOptions(
      baseUrl: '$apiBaseUrl/api/v1/',
      connectTimeout: const Duration(seconds: 10),
      receiveTimeout: const Duration(seconds: 20),
      headers: {Headers.acceptHeader: Headers.jsonContentType},
    ),
  );
  if (adapter != null) {
    dio.httpClientAdapter = adapter;
  }
  return dio;
}

/// Client for endpoints that need no sign-in: register, login and refresh.
///
/// Signed-in requests use `authorizedDioProvider`
/// (core/network/auth_interceptor.dart).
final dioProvider = Provider<Dio>((ref) {
  final dio = createApiDio(adapter: ref.watch(apiHttpAdapterProvider));
  ref.onDispose(dio.close);
  return dio;
});
