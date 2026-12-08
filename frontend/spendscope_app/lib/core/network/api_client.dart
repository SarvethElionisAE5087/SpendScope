import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Backend address, passed at build time without the `/api/v1` path, for
/// example `--dart-define=API_BASE_URL=http://10.0.2.2:8000` on the Android
/// emulator. Never pass secrets this way (docs/ARCHITECTURE.md §3.4).
const String apiBaseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'http://127.0.0.1:8000',
);

/// Hosts a debug build may reach over plain HTTP: the development backend, as
/// in android/app/src/debug/res/xml/network_security_config.xml.
const Set<String> developmentHosts = {'10.0.2.2', 'localhost', '127.0.0.1'};

/// Loopback addresses: traffic to them never leaves the computer, so even a
/// release build may use plain HTTP to them (a locally installed MSIX test
/// build talking to a local backend).
const Set<String> loopbackHosts = {'localhost', '127.0.0.1'};

/// Whether the app may send a request to [uri] (docs/SECURITY.md §5).
///
/// Release builds use HTTPS, except to this computer itself. Flutter's
/// networking does not go through Android's cleartext setting (verified on
/// the emulator on 2026-12-05), so this check is what keeps traffic off plain
/// HTTP, on Windows too.
bool isAllowedConnection(Uri uri, {bool release = kReleaseMode}) =>
    uri.scheme == 'https' ||
    (uri.scheme == 'http' &&
        (release ? loopbackHosts : developmentHosts).contains(uri.host));

/// Why a request was stopped before it left the device.
class InsecureConnectionError implements Exception {
  const InsecureConnectionError();
}

/// Stops any request that [isAllowedConnection] refuses.
class SecureConnectionInterceptor extends Interceptor {
  const SecureConnectionInterceptor({this.release = kReleaseMode});

  final bool release;

  @override
  void onRequest(RequestOptions options, RequestInterceptorHandler handler) {
    if (isAllowedConnection(options.uri, release: release)) {
      handler.next(options);
    } else {
      handler.reject(
        DioException(
          requestOptions: options,
          error: const InsecureConnectionError(),
        ),
      );
    }
  }
}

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
  dio.interceptors.add(const SecureConnectionInterceptor());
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
