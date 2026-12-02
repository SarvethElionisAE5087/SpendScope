import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:spendscope_app/core/auth/token_manager.dart';
import 'package:spendscope_app/core/network/api_client.dart';
import 'package:spendscope_app/core/network/api_exception.dart';

/// Adds the access token to requests and renews it when it has expired.
///
/// On a `401` the interceptor refreshes the tokens once and repeats the
/// request once (docs/ARCHITECTURE.md §6). If the refresh fails, the original
/// `401` is passed on and [TokenManager.sessionEnded] signs the user out.
class AuthInterceptor extends Interceptor {
  AuthInterceptor({required this._tokens, required this._dio});

  static const String _retriedKey = 'spendscope.retried_after_refresh';

  final TokenManager _tokens;
  final Dio _dio;

  @override
  void onRequest(RequestOptions options, RequestInterceptorHandler handler) {
    final token = _tokens.accessToken;
    if (token != null) {
      options.headers['Authorization'] = 'Bearer $token';
    }
    handler.next(options);
  }

  @override
  Future<void> onError(
    DioException err,
    ErrorInterceptorHandler handler,
  ) async {
    final options = err.requestOptions;
    if (err.response?.statusCode != 401 || options.extra[_retriedKey] == true) {
      handler.next(err);
      return;
    }
    try {
      if (!await _tokens.refresh()) {
        handler.next(err);
        return;
      }
      options.extra[_retriedKey] = true;
      handler.resolve(await _dio.fetch<dynamic>(options));
    } on DioException catch (retryError) {
      handler.next(retryError);
    } on ApiException {
      // The refresh itself failed (for example no connection): report the
      // original error; the stored tokens are kept for a later attempt.
      handler.next(err);
    }
  }
}

/// Client for endpoints that need a signed-in user.
final authorizedDioProvider = Provider<Dio>((ref) {
  final dio = createApiDio(adapter: ref.watch(apiHttpAdapterProvider));
  dio.interceptors.add(
    AuthInterceptor(tokens: ref.watch(tokenManagerProvider), dio: dio),
  );
  ref.onDispose(dio.close);
  return dio;
});
