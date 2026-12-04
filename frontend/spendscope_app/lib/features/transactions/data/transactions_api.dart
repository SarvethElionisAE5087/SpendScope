import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/core/money/money.dart';
import 'package:spendscope_app/core/network/api_call.dart';
import 'package:spendscope_app/core/network/auth_interceptor.dart';

const Map<String, String> paymentMethodLabels = {
  'cash': 'Cash',
  'card': 'Card',
  'upi': 'UPI',
  'bank_transfer': 'Bank transfer',
  'wallet': 'Wallet',
  'other': 'Other',
};

/// The category or income source shown with a transaction.
class Reference {
  const Reference({
    required this.id,
    required this.name,
    this.icon,
    this.color,
  });

  factory Reference.fromJson(Map<String, dynamic> json) => Reference(
    id: json['id'] as String,
    name: json['name'] as String,
    icon: json['icon'] as String?,
    color: json['color'] as String?,
  );

  final String id;
  final String name;
  final String? icon;
  final String? color;
}

/// An income or expense (docs/API_DOCUMENTATION.md §3.6).
class Transaction {
  const Transaction({
    required this.id,
    required this.type,
    required this.amount,
    required this.occurredOn,
    this.category,
    this.incomeSource,
    this.merchant,
    this.note,
    this.paymentMethod,
  });

  factory Transaction.fromJson(Map<String, dynamic> json) => Transaction(
    id: json['id'] as String,
    type: json['type'] as String,
    amount: Money.fromApi(json['amount'] as String, json['currency'] as String),
    occurredOn: Dates.fromApi(json['occurred_on'] as String),
    category: json['category'] == null
        ? null
        : Reference.fromJson(json['category'] as Map<String, dynamic>),
    incomeSource: json['income_source'] == null
        ? null
        : Reference.fromJson(json['income_source'] as Map<String, dynamic>),
    merchant: json['merchant'] as String?,
    note: json['note'] as String?,
    paymentMethod: json['payment_method'] as String?,
  );

  final String id;

  /// `expense` or `income`.
  final String type;
  final Money amount;
  final DateTime occurredOn;
  final Reference? category;
  final Reference? incomeSource;
  final String? merchant;
  final String? note;
  final String? paymentMethod;

  bool get isIncome => type == 'income';

  /// The fields that recreate this transaction, for undoing a delete.
  Map<String, Object?> toCreateFields() => {
    'type': type,
    'amount': amount.toApi(),
    'occurred_on': Dates.toApi(occurredOn),
    'category_id': ?category?.id,
    'income_source_id': ?incomeSource?.id,
    'merchant': ?merchant,
    'note': ?note,
    'payment_method': ?paymentMethod,
  };
}

/// What the list shows. Empty filters mean "everything".
class TransactionFilters {
  const TransactionFilters({
    this.type,
    this.from,
    this.to,
    this.categoryId,
    this.search,
  });

  final String? type;
  final DateTime? from;
  final DateTime? to;
  final String? categoryId;
  final String? search;

  bool get isEmpty =>
      type == null &&
      from == null &&
      to == null &&
      categoryId == null &&
      search == null;

  Map<String, Object> toQuery() => {
    'type': ?type,
    if (from != null) 'from': Dates.toApi(from!),
    if (to != null) 'to': Dates.toApi(to!),
    'category_id': ?categoryId,
    'q': ?search,
  };
}

class TransactionPage {
  const TransactionPage({
    required this.items,
    required this.nextCursor,
    required this.income,
    required this.expense,
  });

  final List<Transaction> items;
  final String? nextCursor;

  /// Totals over everything matching the filters, as decimal strings.
  final String income;
  final String expense;
}

/// Calls `/transactions`. Every method throws `ApiException` on failure.
class TransactionsApi {
  TransactionsApi(this._dio);

  final Dio _dio;

  Future<TransactionPage> list(
    TransactionFilters filters, {
    String? cursor,
    int limit = 50,
  }) async {
    final response = await apiCall(
      () => _dio.get<Map<String, dynamic>>(
        'transactions',
        queryParameters: {
          ...filters.toQuery(),
          'cursor': ?cursor,
          'limit': limit,
        },
      ),
    );
    final body = response.data!;
    final totals = body['totals'] as Map<String, dynamic>;
    return TransactionPage(
      items: [
        for (final item in body['items'] as List<dynamic>)
          Transaction.fromJson(item as Map<String, dynamic>),
      ],
      nextCursor: body['next_cursor'] as String?,
      income: totals['income'] as String,
      expense: totals['expense'] as String,
    );
  }

  Future<Transaction> get(String id) async {
    final response = await apiCall(
      () => _dio.get<Map<String, dynamic>>('transactions/$id'),
    );
    return Transaction.fromJson(response.data!);
  }

  /// [idempotencyKey] makes the request safe to retry: the backend returns the
  /// original transaction instead of creating a second one.
  Future<Transaction> create(
    Map<String, Object?> fields, {
    required String idempotencyKey,
  }) async {
    final response = await apiCall(
      () => _dio.post<Map<String, dynamic>>(
        'transactions',
        data: fields,
        options: Options(headers: {'Idempotency-Key': idempotencyKey}),
      ),
    );
    return Transaction.fromJson(response.data!);
  }

  Future<Transaction> update(String id, Map<String, Object?> changes) async {
    final response = await apiCall(
      () => _dio.patch<Map<String, dynamic>>('transactions/$id', data: changes),
    );
    return Transaction.fromJson(response.data!);
  }

  Future<void> delete(String id) =>
      apiCall(() => _dio.delete<void>('transactions/$id'));
}

final transactionsApiProvider = Provider<TransactionsApi>(
  (ref) => TransactionsApi(ref.watch(authorizedDioProvider)),
);
