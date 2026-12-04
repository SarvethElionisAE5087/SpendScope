import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';
import 'package:spendscope_app/features/transactions/data/transactions_api.dart';

/// What the transaction list shows.
class TransactionListState {
  const TransactionListState({
    this.filters = const TransactionFilters(),
    this.items = const [],
    this.nextCursor,
    this.income = '0.00',
    this.expense = '0.00',
    this.loading = true,
    this.loadingMore = false,
    this.error,
  });

  final TransactionFilters filters;
  final List<Transaction> items;
  final String? nextCursor;

  /// Totals over everything matching the filters (decimal strings).
  final String income;
  final String expense;
  final bool loading;
  final bool loadingMore;
  final String? error;

  bool get hasMore => nextCursor != null;

  TransactionListState copyWith({
    TransactionFilters? filters,
    List<Transaction>? items,
    String? Function()? nextCursor,
    String? income,
    String? expense,
    bool? loading,
    bool? loadingMore,
    String? Function()? error,
  }) => TransactionListState(
    filters: filters ?? this.filters,
    items: items ?? this.items,
    nextCursor: nextCursor != null ? nextCursor() : this.nextCursor,
    income: income ?? this.income,
    expense: expense ?? this.expense,
    loading: loading ?? this.loading,
    loadingMore: loadingMore ?? this.loadingMore,
    error: error != null ? error() : this.error,
  );
}

/// Loads pages of transactions for the current filters (T-206).
class TransactionListController extends Notifier<TransactionListState> {
  /// Counts loads, so a slow response for old filters cannot overwrite a
  /// newer one.
  int _generation = 0;

  @override
  TransactionListState build() {
    ref.watch(signedInUserIdProvider); // start over for a different user
    unawaited(Future.microtask(() => _load(const TransactionFilters())));
    return const TransactionListState();
  }

  TransactionsApi get _api => ref.read(transactionsApiProvider);

  Future<void> setFilters(TransactionFilters filters) => _load(filters);

  /// Reloads the first page, for example after a transaction was added.
  Future<void> refresh() => _load(state.filters);

  Future<void> loadMore() async {
    final cursor = state.nextCursor;
    if (cursor == null || state.loadingMore || state.loading) {
      return;
    }
    final generation = _generation;
    state = state.copyWith(loadingMore: true);
    try {
      final page = await _api.list(state.filters, cursor: cursor);
      if (!ref.mounted || generation != _generation) {
        return;
      }
      state = state.copyWith(
        items: [...state.items, ...page.items],
        nextCursor: () => page.nextCursor,
        loadingMore: false,
      );
    } on ApiException catch (error) {
      if (ref.mounted && generation == _generation) {
        state = state.copyWith(loadingMore: false, error: () => error.message);
      }
    }
  }

  Future<void> _load(TransactionFilters filters) async {
    final generation = ++_generation;
    state = state.copyWith(filters: filters, loading: true, error: () => null);
    try {
      final page = await _api.list(filters);
      if (!ref.mounted || generation != _generation) {
        return;
      }
      state = TransactionListState(
        filters: filters,
        items: page.items,
        nextCursor: page.nextCursor,
        income: page.income,
        expense: page.expense,
        loading: false,
      );
    } on ApiException catch (error) {
      if (ref.mounted && generation == _generation) {
        state = state.copyWith(loading: false, error: () => error.message);
      }
    }
  }
}

final transactionListProvider =
    NotifierProvider<TransactionListController, TransactionListState>(
      TransactionListController.new,
    );
