import 'package:dio/dio.dart';

import 'package:spendscope_app/core/network/api_exception.dart';

/// Runs [request] and turns Dio errors into [ApiException]s.
Future<T> apiCall<T>(Future<T> Function() request) async {
  try {
    return await request();
  } on DioException catch (error) {
    throw ApiException.fromDio(error);
  }
}
