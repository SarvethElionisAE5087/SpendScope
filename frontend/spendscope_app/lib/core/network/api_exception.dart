import 'dart:convert';

import 'package:dio/dio.dart';

import 'package:spendscope_app/core/network/api_client.dart';

/// A failed backend request, in a form screens can show.
///
/// The backend answers errors with RFC 9457 problem details: a stable `code`,
/// a human-readable `detail` and, for invalid input, per-field `errors`
/// (docs/API_DOCUMENTATION.md §1). [message] is always safe to show the user.
class ApiException implements Exception {
  const ApiException({
    required this.message,
    this.code = 'unknown',
    this.status,
    this.fieldErrors = const {},
    this.retryAfter,
  });

  /// Maps a Dio error to an [ApiException]. Never includes request data.
  factory ApiException.fromDio(DioException error) {
    switch (error.type) {
      case DioExceptionType.connectionTimeout:
      case DioExceptionType.sendTimeout:
      case DioExceptionType.receiveTimeout:
      case DioExceptionType.connectionError:
        return const ApiException(
          code: networkErrorCode,
          message:
              "Can't reach SpendScope. Check your internet connection and "
              'try again.',
        );
      case DioExceptionType.badResponse:
        return _fromResponse(error.response!);
      case DioExceptionType.unknown when error.error is InsecureConnectionError:
        return const ApiException(
          code: insecureConnectionCode,
          message:
              'SpendScope only connects to its server over a secure '
              'connection (HTTPS).',
        );
      case DioExceptionType.badCertificate:
      case DioExceptionType.cancel:
      case DioExceptionType.transformTimeout:
      case DioExceptionType.unknown:
        return const ApiException(message: _genericMessage);
    }
  }

  static const String networkErrorCode = 'network_error';
  static const String insecureConnectionCode = 'insecure_connection';
  static const String _genericMessage =
      'Something went wrong. Please try again.';

  final String message;

  /// The backend's stable error code, such as `invalid_credentials`.
  final String code;
  final int? status;

  /// Problems with individual request fields, keyed by field name.
  final Map<String, String> fieldErrors;

  /// How long to wait before trying again (`429 rate_limited`).
  final Duration? retryAfter;

  bool get isNetworkError => code == networkErrorCode;

  bool get isUnauthorized => status == 401;

  static ApiException _fromResponse(Response<dynamic> response) {
    final status = response.statusCode;
    final body = _problemBody(response.data);
    final code = body['code'] is String ? body['code'] as String : 'unknown';
    final retryAfterSeconds = int.tryParse(
      response.headers.value('retry-after') ?? '',
    );
    final retryAfter = retryAfterSeconds == null
        ? null
        : Duration(seconds: retryAfterSeconds);

    final fieldErrors = <String, String>{};
    final errors = body['errors'];
    if (errors is List) {
      for (final entry in errors) {
        if (entry is Map &&
            entry['field'] is String &&
            entry['message'] is String) {
          fieldErrors.putIfAbsent(
            entry['field'] as String,
            () => entry['message'] as String,
          );
        }
      }
    }

    final String message;
    if (status == 429) {
      message = rateLimitMessage(retryAfter);
    } else if (status != null && status >= 500) {
      message =
          'SpendScope is having trouble right now. Please try again in a '
          'moment.';
    } else if (body['detail'] is String) {
      message = body['detail'] as String;
    } else {
      message = _genericMessage;
    }

    return ApiException(
      message: message,
      code: code,
      status: status,
      fieldErrors: fieldErrors,
      retryAfter: retryAfter,
    );
  }

  /// "Too many attempts. Try again in 2 minutes." and similar.
  static String rateLimitMessage(Duration? retryAfter) {
    if (retryAfter == null) {
      return 'Too many attempts. Please wait a moment and try again.';
    }
    final seconds = retryAfter.inSeconds;
    final wait = seconds < 120
        ? '$seconds seconds'
        : '${(seconds / 60).ceil()} minutes';
    return 'Too many attempts. Try again in $wait.';
  }

  static Map<String, dynamic> _problemBody(Object? data) {
    if (data is Map<String, dynamic>) {
      return data;
    }
    if (data is String && data.isNotEmpty) {
      try {
        final decoded = jsonDecode(data);
        if (decoded is Map<String, dynamic>) {
          return decoded;
        }
      } on FormatException {
        // Not JSON, for example an HTML error page from a proxy.
      }
    }
    return const {};
  }

  @override
  String toString() => 'ApiException($status $code)';
}
