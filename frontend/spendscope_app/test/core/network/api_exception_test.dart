import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:spendscope_app/core/network/api_client.dart';
import 'package:spendscope_app/core/network/api_exception.dart';

import '../../helpers/fake_backend.dart';

/// Sends one request to [backend] and returns the resulting [ApiException].
Future<ApiException> errorFor(FakeBackend backend) async {
  final dio = createApiDio(adapter: backend);
  try {
    await dio.get<Object?>('anything');
  } on DioException catch (error) {
    return ApiException.fromDio(error);
  }
  fail('the request should have failed');
}

void main() {
  test(
    'reads the code, detail and field errors of a problem response',
    () async {
      final backend = FakeBackend()
        ..on(
          'GET',
          'anything',
          (_) => FakeResponse.problem(
            422,
            'validation_error',
            detail: 'One or more fields are invalid.',
            errors: [
              {'field': 'password', 'message': 'Use at least 10 characters.'},
            ],
          ),
        );

      final error = await errorFor(backend);

      expect(error.status, 422);
      expect(error.code, 'validation_error');
      expect(error.message, 'One or more fields are invalid.');
      expect(error.fieldErrors, {'password': 'Use at least 10 characters.'});
    },
  );

  test('turns Retry-After into a readable wait', () async {
    final backend = FakeBackend()
      ..on(
        'GET',
        'anything',
        (_) => FakeResponse.problem(
          429,
          'rate_limited',
          headers: {'retry-after': '240'},
        ),
      );

    final error = await errorFor(backend);

    expect(error.code, 'rate_limited');
    expect(error.retryAfter, const Duration(seconds: 240));
    expect(error.message, 'Too many attempts. Try again in 4 minutes.');
    expect(
      ApiException.rateLimitMessage(const Duration(seconds: 60)),
      'Too many attempts. Try again in 60 seconds.',
    );
  });

  test(
    'a lost connection is a network error with a friendly message',
    () async {
      final error = await errorFor(FakeBackend()..offline = true);

      expect(error.isNetworkError, isTrue);
      expect(error.status, isNull);
      expect(error.message, contains("Can't reach SpendScope"));
    },
  );

  test('server errors never show internal details', () async {
    final backend = FakeBackend()
      ..on(
        'GET',
        'anything',
        (_) => FakeResponse.problem(500, 'internal', detail: 'Traceback ...'),
      );

    final error = await errorFor(backend);

    expect(error.status, 500);
    expect(error.message, isNot(contains('Traceback')));
    expect(error.message, contains('having trouble'));
  });
}
