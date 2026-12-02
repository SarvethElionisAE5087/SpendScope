import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:spendscope_app/core/network/api_client.dart';

void main() {
  test('targets the versioned backend API with JSON and timeouts', () {
    final container = ProviderContainer();
    addTearDown(container.dispose);

    final dio = container.read(dioProvider);

    // No --dart-define in tests, so the local development default applies.
    expect(dio.options.baseUrl, 'http://127.0.0.1:8000/api/v1/');
    expect(dio.options.headers[Headers.acceptHeader], Headers.jsonContentType);
    expect(dio.options.connectTimeout, const Duration(seconds: 10));
    expect(dio.options.receiveTimeout, const Duration(seconds: 20));
  });
}
