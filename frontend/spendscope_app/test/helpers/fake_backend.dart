import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';

import 'package:spendscope_app/core/storage/token_store.dart';

typedef FakeHandler = FakeResponse Function(RequestOptions request);

/// A response from [FakeBackend].
class FakeResponse {
  const FakeResponse(this.status, [this.body, this.headers = const {}]);

  /// An RFC 9457 problem response, as the real backend sends for errors.
  factory FakeResponse.problem(
    int status,
    String code, {
    String detail = 'Request failed.',
    List<Map<String, String>>? errors,
    Map<String, String> headers = const {},
  }) => FakeResponse(status, {
    'type': 'https://spendscope.app/problems/${code.replaceAll('_', '-')}',
    'title': 'Request failed',
    'status': status,
    'code': code,
    'detail': detail,
    'request_id': 'test-request',
    'errors': ?errors,
  }, headers);

  final int status;
  final Object? body;
  final Map<String, String> headers;
}

/// Stands in for the SpendScope backend in tests, below Dio, so the app's
/// real clients, interceptors and error mapping all run.
///
/// Register responses with [on] or [reply], keyed by method and the path
/// relative to `/api/v1/`, for example `('POST', 'auth/login')`. Unknown
/// requests get a 404 problem.
class FakeBackend implements HttpClientAdapter {
  final Map<String, FakeHandler> _handlers = {};
  final Map<String, Future<void>> _holds = {};

  /// Every request received, in order.
  final List<RequestOptions> requests = [];

  /// When true, every request fails as if there were no connection.
  bool offline = false;

  void on(String method, String path, FakeHandler handler) =>
      _handlers['$method $path'] = handler;

  void reply(String method, String path, int status, [Object? body]) =>
      on(method, path, (_) => FakeResponse(status, body));

  /// Makes requests to [method] [path] wait until the returned completer
  /// completes, so a test can choose which reply arrives last.
  Completer<void> hold(String method, String path) {
    final release = Completer<void>();
    _holds['$method $path'] = release.future;
    return release;
  }

  List<RequestOptions> requestsTo(String method, String path) => [
    for (final request in requests)
      if (request.method == method && request.path == path) request,
  ];

  /// The JSON body of the latest request to [method] [path].
  Map<String, dynamic> lastBody(String method, String path) =>
      requestsTo(method, path).last.data as Map<String, dynamic>;

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    requests.add(options);
    if (offline) {
      throw DioException.connectionError(
        requestOptions: options,
        reason: 'The test backend is offline.',
      );
    }
    final key = '${options.method} ${options.path}';
    final hold = _holds[key];
    if (hold != null) {
      await hold;
    }
    final handler = _handlers[key];
    final response =
        handler?.call(options) ?? FakeResponse.problem(404, 'not_found');
    final hasBody = response.body != null;
    // A String body is sent as it is (for example CSV), with the headers the
    // test gives; anything else is sent as JSON.
    final raw = response.body is String;
    return ResponseBody.fromString(
      raw
          ? response.body! as String
          : (hasBody ? jsonEncode(response.body) : ''),
      response.status,
      headers: {
        if (hasBody && !raw)
          Headers.contentTypeHeader: [
            response.status >= 400
                ? 'application/problem+json'
                : Headers.jsonContentType,
          ],
        for (final header in response.headers.entries)
          header.key: [header.value],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}

/// [TokenStore] kept in memory, in place of the platform's secure storage.
class InMemoryTokenStore implements TokenStore {
  InMemoryTokenStore([this.refreshToken]);

  String? refreshToken;

  @override
  Future<String?> readRefreshToken() async => refreshToken;

  @override
  Future<void> writeRefreshToken(String token) async => refreshToken = token;

  @override
  Future<void> deleteRefreshToken() async => refreshToken = null;
}
