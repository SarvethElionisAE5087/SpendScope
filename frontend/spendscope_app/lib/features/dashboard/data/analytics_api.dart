import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/core/network/api_call.dart';
import 'package:spendscope_app/core/network/auth_interceptor.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';

/// Spending in one main category (sub-categories included).
class CategorySpend {
  const CategorySpend({
    required this.name,
    required this.amount,
    required this.percent,
    this.icon,
    this.color,
  });

  factory CategorySpend.fromJson(Map<String, dynamic> json) => CategorySpend(
    name: json['name'] as String,
    amount: json['amount'] as String,
    percent: json['percent'] as String,
    icon: json['icon'] as String?,
    color: json['color'] as String?,
  );

  final String name;
  final String amount;
  final String percent;
  final String? icon;
  final String? color;
}

class GoalProgress {
  const GoalProgress({
    required this.id,
    required this.name,
    required this.saved,
    required this.target,
    required this.percent,
    required this.status,
  });

  factory GoalProgress.fromJson(Map<String, dynamic> json) => GoalProgress(
    id: json['id'] as String,
    name: json['name'] as String,
    saved: json['saved'] as String,
    target: json['target'] as String,
    percent: json['percent'] as String,
    status: json['status'] as String,
  );

  final String id;
  final String name;
  final String saved;
  final String target;
  final String percent;

  /// `active` or `achieved`: the dashboard leaves out paused and cancelled.
  final String status;
}

class RecentTransaction {
  const RecentTransaction({
    required this.id,
    required this.type,
    required this.amount,
    required this.occurredOn,
    this.merchant,
    this.categoryName,
  });

  factory RecentTransaction.fromJson(Map<String, dynamic> json) =>
      RecentTransaction(
        id: json['id'] as String,
        type: json['type'] as String,
        amount: json['amount'] as String,
        occurredOn: Dates.fromApi(json['occurred_on'] as String),
        merchant: json['merchant'] as String?,
        categoryName: json['category_name'] as String?,
      );

  final String id;
  final String type;
  final String amount;
  final DateTime occurredOn;
  final String? merchant;
  final String? categoryName;
}

/// The month at a glance (docs/API_DOCUMENTATION.md §3.10).
class DashboardData {
  const DashboardData({
    required this.month,
    required this.currency,
    required this.income,
    required this.expense,
    required this.net,
    required this.savingsRate,
    required this.byCategory,
    required this.budgetsOnTrack,
    required this.budgetsWarning,
    required this.budgetsExceeded,
    required this.goals,
    required this.recent,
  });

  factory DashboardData.fromJson(Map<String, dynamic> json) {
    final budgets = json['budgets'] as Map<String, dynamic>;
    return DashboardData(
      month: json['month'] as String,
      currency: json['currency'] as String,
      income: json['income_total'] as String,
      expense: json['expense_total'] as String,
      net: json['net'] as String,
      savingsRate: json['savings_rate_percent'] as String?,
      byCategory: [
        for (final item in json['by_category'] as List<dynamic>)
          CategorySpend.fromJson(item as Map<String, dynamic>),
      ],
      budgetsOnTrack: budgets['on_track'] as int,
      budgetsWarning: budgets['warning'] as int,
      budgetsExceeded: budgets['exceeded'] as int,
      goals: [
        for (final item in json['goals'] as List<dynamic>)
          GoalProgress.fromJson(item as Map<String, dynamic>),
      ],
      recent: [
        for (final item in json['recent_transactions'] as List<dynamic>)
          RecentTransaction.fromJson(item as Map<String, dynamic>),
      ],
    );
  }

  final String month;
  final String currency;
  final String income;
  final String expense;
  final String net;

  /// Null when there was no income.
  final String? savingsRate;
  final List<CategorySpend> byCategory;
  final int budgetsOnTrack;
  final int budgetsWarning;
  final int budgetsExceeded;
  final List<GoalProgress> goals;
  final List<RecentTransaction> recent;

  bool get isEmpty =>
      income == '0.00' && expense == '0.00' && recent.isEmpty && goals.isEmpty;
}

class TrendMonth {
  const TrendMonth({
    required this.month,
    required this.income,
    required this.expense,
  });

  factory TrendMonth.fromJson(Map<String, dynamic> json) => TrendMonth(
    month: json['month'] as String,
    income: json['income'] as String,
    expense: json['expense'] as String,
  );

  final String month;
  final String income;
  final String expense;
}

/// Calls `/analytics`. Every method throws `ApiException` on failure.
class AnalyticsApi {
  AnalyticsApi(this._dio);

  final Dio _dio;

  Future<DashboardData> dashboard(String month) async {
    final response = await apiCall(
      () => _dio.get<Map<String, dynamic>>(
        'analytics/dashboard',
        queryParameters: {'month': month},
      ),
    );
    return DashboardData.fromJson(response.data!);
  }

  Future<List<TrendMonth>> trend({int months = 6}) async {
    final response = await apiCall(
      () => _dio.get<Map<String, dynamic>>(
        'analytics/trend',
        queryParameters: {'months': months},
      ),
    );
    return [
      for (final item in response.data!['months'] as List<dynamic>)
        TrendMonth.fromJson(item as Map<String, dynamic>),
    ];
  }
}

final analyticsApiProvider = Provider<AnalyticsApi>(
  (ref) => AnalyticsApi(ref.watch(authorizedDioProvider)),
);

/// The dashboard for a month ("2026-12"). Fetched again each time the
/// dashboard opens, so it reflects transactions added elsewhere.
final dashboardProvider = FutureProvider.autoDispose
    .family<DashboardData, String>((ref, month) {
      ref.watch(signedInUserIdProvider);
      return ref.watch(analyticsApiProvider).dashboard(month);
    });

/// The last six months of income and expenses, oldest first.
final trendProvider = FutureProvider.autoDispose<List<TrendMonth>>((ref) {
  ref.watch(signedInUserIdProvider);
  return ref.watch(analyticsApiProvider).trend();
});
