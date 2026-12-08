import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/core/network/api_call.dart';
import 'package:spendscope_app/core/network/auth_interceptor.dart';

/// A file the backend sent as a download.
class DownloadedFile {
  const DownloadedFile(this.fileName, this.bytes);

  final String fileName;
  final Uint8List bytes;
}

/// Exports and account deletion (T-401, T-402; docs/API_DOCUMENTATION.md
/// §3.4a and §3.11). Every method throws `ApiException` on failure.
class AccountApi {
  AccountApi(this._dio);

  final Dio _dio;

  /// Transactions from [from] to [to] (both inclusive) as CSV.
  Future<DownloadedFile> transactionsCsv(DateTime from, DateTime to) =>
      _download(
        () => _dio.get<List<int>>(
          'transactions/export.csv',
          queryParameters: {'from': Dates.toApi(from), 'to': Dates.toApi(to)},
          options: Options(responseType: ResponseType.bytes),
        ),
        fallbackName: 'spendscope-transactions.csv',
      );

  /// Everything SpendScope holds about the user, as one JSON file.
  Future<DownloadedFile> allMyData() => _download(
    () => _dio.post<List<int>>(
      'users/me/export',
      options: Options(responseType: ResponseType.bytes),
    ),
    fallbackName: 'spendscope-export.json',
  );

  /// Schedules the account for deletion and returns when it will be purged.
  /// Every session ends at once, this one included.
  Future<DateTime> deleteAccount(String password) async {
    final response = await apiCall(
      () => _dio.delete<Map<String, dynamic>>(
        'users/me',
        data: {'password': password},
      ),
    );
    return DateTime.parse(response.data!['purge_after'] as String).toLocal();
  }

  Future<DownloadedFile> _download(
    Future<Response<List<int>>> Function() request, {
    required String fallbackName,
  }) async {
    final response = await apiCall(request);
    return DownloadedFile(
      fileNameFrom(response.headers.value('content-disposition')) ??
          fallbackName,
      Uint8List.fromList(response.data!),
    );
  }

  /// `attachment; filename="x.csv"` -> `x.csv`.
  static String? fileNameFrom(String? contentDisposition) {
    final match = RegExp('filename="([^"/\\\\]+)"')
        .firstMatch(contentDisposition ?? '');
    return match?.group(1);
  }
}

final accountApiProvider = Provider<AccountApi>(
  (ref) => AccountApi(ref.watch(authorizedDioProvider)),
);
