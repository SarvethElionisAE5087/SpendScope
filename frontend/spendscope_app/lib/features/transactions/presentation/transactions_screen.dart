import 'dart:async';

import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/core/layout/app_layout.dart';
import 'package:spendscope_app/core/money/money.dart';
import 'package:spendscope_app/core/widgets/amount_tile.dart';
import 'package:spendscope_app/core/widgets/category_avatar.dart';
import 'package:spendscope_app/core/widgets/error_banner.dart';
import 'package:spendscope_app/features/auth/presentation/widgets/account_menu_button.dart';
import 'package:spendscope_app/features/categories/data/categories_api.dart';
import 'package:spendscope_app/features/profile/presentation/current_profile.dart';
import 'package:spendscope_app/features/transactions/data/transactions_api.dart';
import 'package:spendscope_app/features/transactions/presentation/transaction_list_controller.dart';

/// Transactions grouped by day, newest first, with filters and search (T-206).
/// Adding: the + button on phones; a toolbar button and Ctrl+N on wider windows
/// (T-207).
class TransactionsScreen extends ConsumerWidget {
  const TransactionsScreen({super.key});

  static void openNew(BuildContext context) =>
      context.go(AppRoutes.newTransaction);

  static void openScan(BuildContext context) =>
      context.go(AppRoutes.scanReceipt);

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final wide = MediaQuery.sizeOf(context).width >= AppLayout.compactMaxWidth;
    final profile = ref.watch(currentProfileProvider);

    return CallbackShortcuts(
      bindings: {
        const SingleActivator(LogicalKeyboardKey.keyN, control: true): () =>
            openNew(context),
      },
      child: Focus(
        autofocus: true,
        child: Scaffold(
          appBar: AppBar(
            title: const Text('Transactions'),
            actions: [
              IconButton(
                tooltip: 'Scan receipt',
                icon: const Icon(Icons.document_scanner_outlined),
                onPressed: () => openScan(context),
              ),
              if (wide)
                Padding(
                  padding: const EdgeInsets.only(right: 8),
                  child: Tooltip(
                    message: 'Add transaction (Ctrl+N)',
                    child: FilledButton.icon(
                      onPressed: () => openNew(context),
                      icon: const Icon(Icons.add),
                      label: const Text('Add'),
                    ),
                  ),
                ),
              const AccountMenuButton(),
            ],
          ),
          floatingActionButton: wide
              ? null
              : FloatingActionButton(
                  tooltip: 'Add transaction',
                  onPressed: () => openNew(context),
                  child: const Icon(Icons.add),
                ),
          body: switch (profile) {
            AsyncData(:final value) => _Body(
              locale: value.locale,
              currency: value.baseCurrency,
            ),
            AsyncError(:final error) => Padding(
              padding: const EdgeInsets.all(24),
              child: ErrorBanner(message: '$error'),
            ),
            _ => const Center(child: CircularProgressIndicator()),
          },
        ),
      ),
    );
  }
}

class _Body extends ConsumerWidget {
  const _Body({required this.locale, required this.currency});

  final String locale;
  final String currency;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final state = ref.watch(transactionListProvider);
    final controller = ref.read(transactionListProvider.notifier);
    final width = MediaQuery.sizeOf(context).width;

    final rows = <Widget>[
      _Filters(filters: state.filters),
      _Totals(
        income: Money.fromApi(state.income, currency).format(locale: locale),
        expense: Money.fromApi(state.expense, currency).format(locale: locale),
      ),
      if (state.error != null)
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 8),
          child: ErrorBanner(message: state.error!),
        ),
      if (state.loading)
        const Padding(
          padding: EdgeInsets.all(32),
          child: Center(child: CircularProgressIndicator()),
        )
      else if (state.items.isEmpty)
        _Empty(filtered: !state.filters.isEmpty)
      else ...[
        for (final group in _groupByDay(state.items)) ...[
          _DayHeading(group.first.occurredOn),
          for (final transaction in group)
            _TransactionTile(transaction: transaction, locale: locale),
        ],
        if (state.hasMore)
          // A new key per page, so each page end asks for the next page.
          _LoadMore(
            key: ValueKey(state.items.length),
            onVisible: controller.loadMore,
          ),
      ],
      const SizedBox(height: 88), // room above the + button
    ];

    return RefreshIndicator(
      onRefresh: controller.refresh,
      child: Align(
        alignment: Alignment.topCenter,
        child: ConstrainedBox(
          constraints: BoxConstraints(
            maxWidth: width >= AppLayout.expandedMinWidth
                ? AppLayout.singleColumnMaxWidth + 160
                : double.infinity,
          ),
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            children: rows,
          ),
        ),
      ),
    );
  }

  static List<List<Transaction>> _groupByDay(List<Transaction> items) {
    final groups = <List<Transaction>>[];
    for (final item in items) {
      if (groups.isEmpty || groups.last.first.occurredOn != item.occurredOn) {
        groups.add([item]);
      } else {
        groups.last.add(item);
      }
    }
    return groups;
  }
}

class _Filters extends ConsumerStatefulWidget {
  const _Filters({required this.filters});

  final TransactionFilters filters;

  @override
  ConsumerState<_Filters> createState() => _FiltersState();
}

class _FiltersState extends ConsumerState<_Filters> {
  late final _search = TextEditingController(text: widget.filters.search);
  Timer? _debounce;

  @override
  void dispose() {
    _debounce?.cancel();
    _search.dispose();
    super.dispose();
  }

  void _apply(TransactionFilters filters) =>
      ref.read(transactionListProvider.notifier).setFilters(filters);

  TransactionFilters _with({
    String? Function()? type,
    DateTime? Function()? from,
    DateTime? Function()? to,
    String? Function()? categoryId,
    String? Function()? search,
  }) {
    final f = widget.filters;
    return TransactionFilters(
      type: type != null ? type() : f.type,
      from: from != null ? from() : f.from,
      to: to != null ? to() : f.to,
      categoryId: categoryId != null ? categoryId() : f.categoryId,
      search: search != null ? search() : f.search,
    );
  }

  void _onSearchChanged(String text) {
    _debounce?.cancel();
    _debounce = Timer(const Duration(milliseconds: 400), () {
      final value = text.trim();
      _apply(_with(search: () => value.isEmpty ? null : value));
    });
  }

  Future<void> _pickDates() async {
    final today = Dates.today();
    final range = await showDateRangePicker(
      context: context,
      firstDate: DateTime(2000),
      lastDate: today.add(const Duration(days: 365)),
      initialDateRange: widget.filters.from != null && widget.filters.to != null
          ? DateTimeRange(start: widget.filters.from!, end: widget.filters.to!)
          : null,
    );
    if (range != null) {
      _apply(_with(from: () => range.start, to: () => range.end));
    }
  }

  @override
  Widget build(BuildContext context) {
    final filters = widget.filters;
    final categories = ref.watch(categoriesProvider).value ?? const [];
    final category = categories
        .where((c) => c.id == filters.categoryId)
        .firstOrNull;
    final datesLabel = filters.from == null
        ? 'Any date'
        : '${Dates.short(filters.from!)} – ${Dates.short(filters.to!)}';

    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          TextField(
            controller: _search,
            onChanged: _onSearchChanged,
            textInputAction: TextInputAction.search,
            decoration: InputDecoration(
              labelText: 'Search merchant or note',
              prefixIcon: const Icon(Icons.search),
              suffixIcon: _search.text.isEmpty
                  ? null
                  : IconButton(
                      tooltip: 'Clear search',
                      icon: const Icon(Icons.close),
                      onPressed: () {
                        _search.clear();
                        _onSearchChanged('');
                      },
                    ),
            ),
          ),
          const SizedBox(height: 12),
          SegmentedButton<String?>(
            segments: const [
              ButtonSegment(value: null, label: Text('All')),
              ButtonSegment(value: 'expense', label: Text('Expenses')),
              ButtonSegment(value: 'income', label: Text('Income')),
            ],
            selected: {filters.type},
            showSelectedIcon: false,
            onSelectionChanged: (selection) =>
                _apply(_with(type: () => selection.first)),
          ),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              ActionChip(
                avatar: const Icon(Icons.date_range, size: 18),
                label: Text(datesLabel),
                onPressed: _pickDates,
              ),
              PopupMenuButton<String?>(
                tooltip: 'Filter by category',
                onSelected: (id) => _apply(_with(categoryId: () => id)),
                itemBuilder: (context) => [
                  const PopupMenuItem(child: Text('Any category')),
                  for (final c in categories.where((c) => !c.isArchived))
                    PopupMenuItem(
                      value: c.id,
                      child: Text(c.parentId == null ? c.name : '   ${c.name}'),
                    ),
                ],
                child: Chip(
                  avatar: const Icon(Icons.category_outlined, size: 18),
                  label: Text(category?.name ?? 'Any category'),
                ),
              ),
              if (!filters.isEmpty)
                TextButton(
                  onPressed: () {
                    _search.clear();
                    _apply(const TransactionFilters());
                  },
                  child: const Text('Clear filters'),
                ),
            ],
          ),
        ],
      ),
    );
  }
}

class _Totals extends StatelessWidget {
  const _Totals({required this.income, required this.expense});

  final String income;
  final String expense;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    Widget total(String label, String value) => Expanded(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label, style: theme.textTheme.labelLarge),
          const SizedBox(height: 4),
          Text(value, style: theme.textTheme.titleMedium),
        ],
      ),
    );
    return Card(
      margin: const EdgeInsets.fromLTRB(16, 12, 16, 8),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Row(
          children: [total('Income', income), total('Expenses', expense)],
        ),
      ),
    );
  }
}

class _DayHeading extends StatelessWidget {
  const _DayHeading(this.date);

  final DateTime date;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 16, 16, 4),
      child: Semantics(
        header: true,
        child: Text(
          Dates.dayHeading(date),
          style: theme.textTheme.titleSmall?.copyWith(
            color: theme.colorScheme.onSurfaceVariant,
          ),
        ),
      ),
    );
  }
}

class _TransactionTile extends StatelessWidget {
  const _TransactionTile({required this.transaction, required this.locale});

  final Transaction transaction;
  final String locale;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final t = transaction;
    final title =
        t.merchant ??
        t.category?.name ??
        t.incomeSource?.name ??
        (t.isIncome ? 'Income' : 'Expense');
    final details = [
      if (t.merchant != null && t.category != null) t.category!.name,
      if (t.incomeSource != null && title != t.incomeSource!.name)
        t.incomeSource!.name,
      ?t.note,
    ].join(' · ');
    final amount = t.isIncome
        ? t.amount.format(locale: locale, signed: true)
        : '−${t.amount.format(locale: locale)}';

    return AmountTile(
      leading: CategoryAvatar(icon: t.category?.icon, color: t.category?.color),
      title: title,
      subtitle: details.isEmpty ? null : details,
      maxLines: 2,
      amount: amount,
      amountStyle: theme.textTheme.titleSmall?.copyWith(
        color: t.isIncome ? theme.colorScheme.primary : null,
      ),
      onTap: () => context.go(AppRoutes.transaction(t.id)),
    );
  }
}

class _Empty extends StatelessWidget {
  const _Empty({required this.filtered});

  final bool filtered;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.all(32),
      child: Column(
        children: [
          Icon(
            filtered ? Icons.filter_alt_off_outlined : Icons.receipt_long,
            size: 48,
            color: theme.colorScheme.primary,
          ),
          const SizedBox(height: 16),
          Text(
            filtered ? 'Nothing matches these filters' : 'No transactions yet',
            style: theme.textTheme.titleMedium,
            textAlign: TextAlign.center,
          ),
          const SizedBox(height: 8),
          Text(
            filtered
                ? 'Try other filters, or clear them.'
                : 'Add your first expense to start tracking.',
            textAlign: TextAlign.center,
          ),
        ],
      ),
    );
  }
}

/// Asks for the next page as soon as it is built, which the list does when
/// the end comes into view.
class _LoadMore extends StatefulWidget {
  const _LoadMore({super.key, required this.onVisible});

  final Future<void> Function() onVisible;

  @override
  State<_LoadMore> createState() => _LoadMoreState();
}

class _LoadMoreState extends State<_LoadMore> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => widget.onVisible());
  }

  @override
  Widget build(BuildContext context) => const Padding(
    padding: EdgeInsets.all(16),
    child: Center(
      child: CircularProgressIndicator(semanticsLabel: 'Loading more'),
    ),
  );
}
