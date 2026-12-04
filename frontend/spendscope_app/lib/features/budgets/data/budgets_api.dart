import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:spendscope_app/core/network/api_call.dart';
import 'package:spendscope_app/core/network/auth_interceptor.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';

/// One month's budget for a category, or the overall budget
/// (docs/API_DOCUMENTATION.md §3.8). Amounts are decimal strings.
class Budget {
  const Budget({
    required this.id,
    required this.month,
    required this.amount,
    required this.repeatsMonthly,
    required this.alertThresholds,
    required this.spent,
    required this.remaining,
    required this.percentUsed,
    required this.status,
    this.categoryId,
    this.categoryName,
    this.categoryIcon,
    this.categoryColor,
  });

  factory Budget.fromJson(Map<String, dynamic> json) {
    final category = json['category'] as Map<String, dynamic>?;
    return Budget(
      id: json['id'] as String,
      categoryId: category?['id'] as String?,
      categoryName: category?['name'] as String?,
      categoryIcon: category?['icon'] as String?,
      categoryColor: category?['color'] as String?,
      month: json['month'] as String,
      amount: json['amount'] as String,
      repeatsMonthly: json['repeats_monthly'] as bool,
      alertThresholds: [
        for (final value in json['alert_thresholds'] as List<dynamic>)
          value as int,
      ],
      spent: json['spent'] as String,
      remaining: json['remaining'] as String,
      percentUsed: json['percent_used'] as String,
      status: json['status'] as String,
    );
  }

  final String id;

  /// Null for the overall monthly budget.
  final String? categoryId;
  final String? categoryName;
  final String? categoryIcon;
  final String? categoryColor;
  final String month;
  final String amount;
  final bool repeatsMonthly;
  final List<int> alertThresholds;
  final String spent;
  final String remaining;
  final String percentUsed;

  /// `ok`, `warning` or `exceeded`.
  final String status;
}

class BudgetMonth {
  const BudgetMonth({
    required this.month,
    required this.items,
    required this.overall,
  });

  factory BudgetMonth.fromJson(Map<String, dynamic> json) => BudgetMonth(
    month: json['month'] as String,
    items: [
      for (final item in json['items'] as List<dynamic>)
        Budget.fromJson(item as Map<String, dynamic>),
    ],
    overall: json['overall'] == null
        ? null
        : Budget.fromJson(json['overall'] as Map<String, dynamic>),
  );

  final String month;
  final List<Budget> items;
  final Budget? overall;
}

/// Calls `/budgets`. Every method throws `ApiException` on failure.
class BudgetsApi {
  BudgetsApi(this._dio);

  final Dio _dio;

  Future<BudgetMonth> month(String month) async {
    final response = await apiCall(
      () => _dio.get<Map<String, dynamic>>(
        'budgets',
        queryParameters: {'month': month},
      ),
    );
    return BudgetMonth.fromJson(response.data!);
  }

  Future<Budget> create(Map<String, Object?> fields) async {
    final response = await apiCall(
      () => _dio.post<Map<String, dynamic>>('budgets', data: fields),
    );
    return Budget.fromJson(response.data!);
  }

  Future<Budget> update(String id, Map<String, Object?> changes) async {
    final response = await apiCall(
      () => _dio.patch<Map<String, dynamic>>('budgets/$id', data: changes),
    );
    return Budget.fromJson(response.data!);
  }

  Future<void> delete(String id) =>
      apiCall(() => _dio.delete<void>('budgets/$id'));
}

final budgetsApiProvider = Provider<BudgetsApi>(
  (ref) => BudgetsApi(ref.watch(authorizedDioProvider)),
);

/// One month's budgets ("2026-12"). Invalidate after a change.
final budgetMonthProvider = FutureProvider.autoDispose
    .family<BudgetMonth, String>((ref, month) {
      ref.watch(signedInUserIdProvider); // reload for a different user
      return ref.watch(budgetsApiProvider).month(month);
    });
