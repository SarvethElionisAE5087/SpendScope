import 'package:flutter_test/flutter_test.dart';

import 'package:spendscope_app/core/auth/token_manager.dart';
import 'package:spendscope_app/core/network/api_client.dart';
import 'package:spendscope_app/core/network/api_exception.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';

void main() {
  late FakeBackend backend;
  late InMemoryTokenStore store;
  late TokenManager tokens;

  setUp(() {
    backend = FakeBackend();
    store = InMemoryTokenStore();
    tokens = TokenManager(
      publicDio: createApiDio(adapter: backend),
      store: store,
    );
    addTearDown(tokens.dispose);
  });

  test(
    'save keeps the access token in memory and the refresh token stored',
    () async {
      await tokens.save(
        const TokenPair(accessToken: 'access-1', refreshToken: 'rt_1'),
      );

      expect(tokens.accessToken, 'access-1');
      expect(store.refreshToken, 'rt_1');
    },
  );

  test('refresh rotates the stored token', () async {
    store.refreshToken = 'rt_old';
    backend.reply('POST', 'auth/refresh', 200, tokensJson(2));

    expect(await tokens.refresh(), isTrue);

    expect(backend.lastBody('POST', 'auth/refresh'), {
      'refresh_token': 'rt_old',
    });
    expect(tokens.accessToken, 'access-2');
    expect(store.refreshToken, 'rt_test-refresh-2');
  });

  test('without a stored token there is nothing to refresh', () async {
    expect(await tokens.refresh(), isFalse);
    expect(backend.requests, isEmpty);
  });

  test('a rejected token is deleted and ends the session', () async {
    store.refreshToken = 'rt_revoked';
    backend.on(
      'POST',
      'auth/refresh',
      (_) => FakeResponse.problem(401, 'token_reused'),
    );
    final ended = expectLater(tokens.sessionEnded, emits(null));

    expect(await tokens.refresh(), isFalse);

    expect(store.refreshToken, isNull);
    expect(tokens.accessToken, isNull);
    await ended;
  });

  test('without a connection the token is kept for a later attempt', () async {
    store.refreshToken = 'rt_saved';
    backend.offline = true;

    await expectLater(
      tokens.refresh(),
      throwsA(
        isA<ApiException>().having((e) => e.isNetworkError, 'network', true),
      ),
    );
    expect(store.refreshToken, 'rt_saved');
  });

  test('simultaneous refreshes share one request', () async {
    // Each refresh token works once; two requests with it would look like
    // theft to the backend and sign the user out.
    store.refreshToken = 'rt_old';
    backend.reply('POST', 'auth/refresh', 200, tokensJson(2));

    final results = await Future.wait([
      tokens.refresh(),
      tokens.refresh(),
      tokens.refresh(),
    ]);

    expect(results, [true, true, true]);
    expect(backend.requestsTo('POST', 'auth/refresh'), hasLength(1));
  });
}
