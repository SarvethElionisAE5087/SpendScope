import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/core/network/api_call.dart';
import 'package:spendscope_app/core/network/auth_interceptor.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';

/// A savings goal with its progress (docs/API_DOCUMENTATION.md §3.9).
/// Amounts are decimal strings in [currency].
class Goal {
  const Goal({
    required this.id,
    required this.name,
    required this.targetAmount,
    required this.currency,
    required this.status,
    required this.saved,
    required this.remaining,
    required this.percent,
    this.targetDate,
    this.icon,
    this.color,
  });

  factory Goal.fromJson(Map<String, dynamic> json) => Goal(
    id: json['id'] as String,
    name: json['name'] as String,
    targetAmount: json['target_amount'] as String,
    currency: json['currency'] as String,
    targetDate: json['target_date'] == null
        ? null
        : Dates.fromApi(json['target_date'] as String),
    icon: json['icon'] as String?,
    color: json['color'] as String?,
    status: json['status'] as String,
    saved: json['saved'] as String,
    remaining: json['remaining'] as String,
    percent: json['percent'] as String,
  );

  final String id;
  final String name;
  final String targetAmount;
  final String currency;
  final DateTime? targetDate;
  final String? icon;
  final String? color;

  /// `active`, `achieved`, `paused` or `cancelled`.
  final String status;
  final String saved;
  final String remaining;
  final String percent;
}

/// Money put into (positive) or taken out of (negative) a goal.
class Contribution {
  const Contribution({
    required this.id,
    required this.amount,
    required this.contributedOn,
    this.note,
  });

  factory Contribution.fromJson(Map<String, dynamic> json) => Contribution(
    id: json['id'] as String,
    amount: json['amount'] as String,
    contributedOn: Dates.fromApi(json['contributed_on'] as String),
    note: json['note'] as String?,
  );

  final String id;
  final String amount;
  final DateTime contributedOn;
  final String? note;
}

/// Calls `/goals`. Every method throws `ApiException` on failure.
class GoalsApi {
  GoalsApi(this._dio);

  final Dio _dio;

  Future<List<Goal>> list() async {
    final response = await apiCall(
      () => _dio.get<Map<String, dynamic>>('goals'),
    );
    return [
      for (final item in response.data!['items'] as List<dynamic>)
        Goal.fromJson(item as Map<String, dynamic>),
    ];
  }

  Future<Goal> get(String id) async {
    final response = await apiCall(
      () => _dio.get<Map<String, dynamic>>('goals/$id'),
    );
    return Goal.fromJson(response.data!);
  }

  Future<Goal> create(Map<String, Object?> fields) async {
    final response = await apiCall(
      () => _dio.post<Map<String, dynamic>>('goals', data: fields),
    );
    return Goal.fromJson(response.data!);
  }

  Future<Goal> update(String id, Map<String, Object?> changes) async {
    final response = await apiCall(
      () => _dio.patch<Map<String, dynamic>>('goals/$id', data: changes),
    );
    return Goal.fromJson(response.data!);
  }

  Future<void> delete(String id) =>
      apiCall(() => _dio.delete<void>('goals/$id'));

  Future<List<Contribution>> contributions(String goalId) async {
    final response = await apiCall(
      () => _dio.get<Map<String, dynamic>>('goals/$goalId/contributions'),
    );
    return [
      for (final item in response.data!['items'] as List<dynamic>)
        Contribution.fromJson(item as Map<String, dynamic>),
    ];
  }

  /// A negative [amount] withdraws. Returns nothing: reload the goal.
  Future<void> contribute(
    String goalId, {
    required String amount,
    required DateTime on,
    String? note,
  }) => apiCall(
    () => _dio.post<Map<String, dynamic>>(
      'goals/$goalId/contributions',
      data: {
        'amount': amount,
        'contributed_on': Dates.toApi(on),
        'note': ?note,
      },
    ),
  );

  Future<void> deleteContribution(String goalId, String contributionId) =>
      apiCall(
        () => _dio.delete<void>('goals/$goalId/contributions/$contributionId'),
      );
}

final goalsApiProvider = Provider<GoalsApi>(
  (ref) => GoalsApi(ref.watch(authorizedDioProvider)),
);

/// The signed-in user's goals. Invalidate after a change.
final goalsProvider = FutureProvider.autoDispose<List<Goal>>((ref) {
  ref.watch(signedInUserIdProvider); // reload for a different user
  return ref.watch(goalsApiProvider).list();
});
