import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:spendscope_app/core/network/api_call.dart';
import 'package:spendscope_app/core/network/api_client.dart';
import 'package:spendscope_app/core/network/api_exception.dart';

import '../../helpers/fake_backend.dart';

void main() {
  group('isAllowedConnection', () {
    test('HTTPS is always allowed', () {
      expect(
        isAllowedConnection(
          Uri.parse('https://api.example.in/x'),
          release: true,
        ),
        isTrue,
      );
      expect(
        isAllowedConnection(
          Uri.parse('https://api.example.in/x'),
          release: false,
        ),
        isTrue,
      );
    });

    test('debug builds may use plain HTTP to the development backend only', () {
      for (final host in ['10.0.2.2', 'localhost', '127.0.0.1']) {
        expect(
          isAllowedConnection(Uri.parse('http://$host:8000/a'), release: false),
          isTrue,
        );
      }
      expect(
        isAllowedConnection(Uri.parse('http://example.in/a'), release: false),
        isFalse,
      );
    });

    test('release builds use plain HTTP only to this computer', () {
      for (final host in ['localhost', '127.0.0.1']) {
        expect(
          isAllowedConnection(Uri.parse('http://$host:8000/a'), release: true),
          isTrue,
        );
      }
      // 10.0.2.2 leaves the Android device (it is the emulator's host).
      for (final host in ['10.0.2.2', 'example.in', '192.168.1.5']) {
        expect(
          isAllowedConnection(Uri.parse('http://$host:8000/a'), release: true),
          isFalse,
        );
      }
    });
  });

  test('a refused request never reaches the network', () async {
    final backend = FakeBackend()
      ..reply('GET', 'health', 200, {'status': 'ok'});
    final dio = Dio(BaseOptions(baseUrl: 'http://example.in/api/v1/'))
      ..httpClientAdapter = backend
      ..interceptors.add(const SecureConnectionInterceptor(release: true));

    final error = await apiCall(() => dio.get<void>('health'))
        .then<ApiException?>(
          (_) => null,
          onError: (Object e) => e as ApiException,
        );

    expect(error?.code, ApiException.insecureConnectionCode);
    expect(backend.requests, isEmpty);
  });
}
