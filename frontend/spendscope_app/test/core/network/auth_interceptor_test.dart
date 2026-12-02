import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:spendscope_app/core/auth/token_manager.dart';
import 'package:spendscope_app/core/network/api_client.dart';
import 'package:spendscope_app/core/network/auth_interceptor.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';

void main() {
  late FakeBackend backend;
  late InMemoryTokenStore store;
  late TokenManager tokens;
  late Dio dio;

  /// `users/me` succeeds only with the access token [validToken].
  void requireToken(String validToken) => backend.on(
    'GET',
    'users/me',
    (request) => request.headers['Authorization'] == 'Bearer $validToken'
        ? FakeResponse(200, meJson())
        : FakeResponse.problem(401, 'token_expired'),
  );

  setUp(() {
    backend = FakeBackend();
    store = InMemoryTokenStore();
    tokens = TokenManager(
      publicDio: createApiDio(adapter: backend),
      store: store,
    );
    addTearDown(tokens.dispose);
    dio = createApiDio(adapter: backend);
    dio.interceptors.add(AuthInterceptor(tokens: tokens, dio: dio));
  });

  test('sends the access token', () async {
    await tokens.save(
      const TokenPair(accessToken: 'access-1', refreshToken: 'rt_1'),
    );
    requireToken('access-1');

    final response = await dio.get<Map<String, dynamic>>('users/me');

    expect(response.statusCode, 200);
    expect(backend.requestsTo('POST', 'auth/refresh'), isEmpty);
  });

  test(
    'an expired access token is refreshed and the request repeated once',
    () async {
      await tokens.save(
        const TokenPair(accessToken: 'access-1', refreshToken: 'rt_1'),
      );
      backend.reply('POST', 'auth/refresh', 200, tokensJson(2));
      requireToken('access-2');

      final response = await dio.get<Map<String, dynamic>>('users/me');

      expect(response.statusCode, 200);
      expect(backend.requestsTo('GET', 'users/me'), hasLength(2));
      expect(backend.requestsTo('POST', 'auth/refresh'), hasLength(1));
    },
  );

  test('if the refresh is rejected the original 401 is reported', () async {
    await tokens.save(
      const TokenPair(accessToken: 'access-1', refreshToken: 'rt_1'),
    );
    backend.on(
      'POST',
      'auth/refresh',
      (_) => FakeResponse.problem(401, 'token_expired'),
    );
    requireToken('never-valid');

    await expectLater(
      dio.get<Object?>('users/me'),
      throwsA(
        isA<DioException>().having(
          (e) => e.response?.statusCode,
          'status',
          401,
        ),
      ),
    );
    expect(store.refreshToken, isNull);
  });

  test('a request is repeated at most once, so 401s cannot loop', () async {
    await tokens.save(
      const TokenPair(accessToken: 'access-1', refreshToken: 'rt_1'),
    );
    backend.reply('POST', 'auth/refresh', 200, tokensJson(2));
    requireToken('never-valid');

    await expectLater(
      dio.get<Object?>('users/me'),
      throwsA(isA<DioException>()),
    );

    expect(backend.requestsTo('GET', 'users/me'), hasLength(2));
    expect(backend.requestsTo('POST', 'auth/refresh'), hasLength(1));
  });

  test('other errors are passed on without a refresh', () async {
    backend.on(
      'GET',
      'users/me',
      (_) => FakeResponse.problem(422, 'validation_error'),
    );

    await expectLater(
      dio.get<Object?>('users/me'),
      throwsA(isA<DioException>()),
    );
    expect(backend.requestsTo('POST', 'auth/refresh'), isEmpty);
  });
}
