import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:spendscope_app/core/network/api_call.dart';
import 'package:spendscope_app/core/network/auth_interceptor.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';

/// Kinds the backend accepts, with the labels shown to the user.
const Map<String, String> incomeKindLabels = {
  'salary': 'Salary',
  'freelance': 'Freelance',
  'business': 'Business',
  'investment': 'Investment',
  'rental': 'Rental',
  'gift': 'Gift',
  'other': 'Other',
};

const Map<String, String> incomeFrequencyLabels = {
  'weekly': 'Weekly',
  'monthly': 'Monthly',
  'yearly': 'Yearly',
  'irregular': 'Irregular',
};

/// Where income comes from (docs/API_DOCUMENTATION.md §3.5b). Only the name
/// and kind are required (decision D-20).
class IncomeSource {
  const IncomeSource({
    required this.id,
    required this.name,
    required this.kind,
    required this.isActive,
    this.expectedAmount,
    this.expectedFrequency,
    this.payDay,
  });

  factory IncomeSource.fromJson(Map<String, dynamic> json) => IncomeSource(
    id: json['id'] as String,
    name: json['name'] as String,
    kind: json['kind'] as String,
    expectedAmount: json['expected_amount'] as String?,
    expectedFrequency: json['expected_frequency'] as String?,
    payDay: json['pay_day'] as int?,
    isActive: json['is_active'] as bool,
  );

  final String id;
  final String name;
  final String kind;

  /// A decimal string such as "45000.00", in the base currency.
  final String? expectedAmount;
  final String? expectedFrequency;
  final int? payDay;
  final bool isActive;
}

/// Calls `/income-sources`. Every method throws `ApiException` on failure.
class IncomeSourcesApi {
  IncomeSourcesApi(this._dio);

  final Dio _dio;

  Future<List<IncomeSource>> list() async {
    final response = await apiCall(
      () => _dio.get<Map<String, dynamic>>('income-sources'),
    );
    return [
      for (final item in response.data!['items'] as List<dynamic>)
        IncomeSource.fromJson(item as Map<String, dynamic>),
    ];
  }

  Future<IncomeSource> create(Map<String, Object?> fields) async {
    final response = await apiCall(
      () => _dio.post<Map<String, dynamic>>('income-sources', data: fields),
    );
    return IncomeSource.fromJson(response.data!);
  }

  Future<IncomeSource> update(String id, Map<String, Object?> changes) async {
    final response = await apiCall(
      () =>
          _dio.patch<Map<String, dynamic>>('income-sources/$id', data: changes),
    );
    return IncomeSource.fromJson(response.data!);
  }

  Future<void> delete(String id) =>
      apiCall(() => _dio.delete<void>('income-sources/$id'));
}

final incomeSourcesApiProvider = Provider<IncomeSourcesApi>(
  (ref) => IncomeSourcesApi(ref.watch(authorizedDioProvider)),
);

/// The signed-in user's income sources. Invalidate after a change.
final incomeSourcesProvider = FutureProvider<List<IncomeSource>>((ref) {
  ref.watch(signedInUserIdProvider); // reload for a different user
  return ref.watch(incomeSourcesApiProvider).list();
});
