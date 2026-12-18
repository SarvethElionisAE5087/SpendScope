import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/formatting/months.dart';
import 'package:spendscope_app/core/layout/app_layout.dart';
import 'package:spendscope_app/core/money/money.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/theme/app_spacing.dart';
import 'package:spendscope_app/core/widgets/category_avatar.dart';
import 'package:spendscope_app/core/widgets/empty_state.dart';
import 'package:spendscope_app/core/widgets/error_banner.dart';
import 'package:spendscope_app/core/widgets/month_switcher.dart';
import 'package:spendscope_app/core/widgets/responsive.dart';
import 'package:spendscope_app/core/widgets/reveal.dart';
import 'package:spendscope_app/core/widgets/status_progress.dart';
import 'package:spendscope_app/features/auth/presentation/widgets/account_menu_button.dart';
import 'package:spendscope_app/features/budgets/data/budgets_api.dart';
import 'package:spendscope_app/features/categories/data/categories_api.dart';
import 'package:spendscope_app/features/dashboard/data/analytics_api.dart';
import 'package:spendscope_app/features/profile/presentation/current_profile.dart';

/// Monthly budgets with progress (T-306): the overall budget and one per main
/// expense category, for any calendar month (decision D-18).
class BudgetsScreen extends ConsumerStatefulWidget {
  const BudgetsScreen({super.key});

  @override
  ConsumerState<BudgetsScreen> createState() => _BudgetsScreenState();
}

class _BudgetsScreenState extends ConsumerState<BudgetsScreen> {
  String _month = Months.current();

  void _changed() {
    ref
      ..invalidate(budgetMonthProvider(_month))
      ..invalidate(dashboardProvider(_month));
  }

  Future<void> _openForm(BudgetMonth current, {Budget? budget}) async {
    final saved = await showDialog<bool>(
      context: context,
      builder: (context) =>
          _BudgetDialog(month: _month, current: current, budget: budget),
    );
    if (saved ?? false) {
      _changed();
    }
  }

  Future<void> _delete(Budget budget) async {
    final messenger = ScaffoldMessenger.of(context);
    try {
      await ref.read(budgetsApiProvider).delete(budget.id);
      _changed();
      messenger.showSnackBar(const SnackBar(content: Text('Budget deleted')));
    } on ApiException catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(error.message)));
    }
  }

  @override
  Widget build(BuildContext context) {
    final wide = MediaQuery.sizeOf(context).width >= AppLayout.compactMaxWidth;
    final month = ref.watch(budgetMonthProvider(_month));
    final profile = ref.watch(currentProfileProvider).value;
    String money(String amount) => Money.fromApi(
      amount,
      profile?.baseCurrency ?? 'INR',
    ).format(locale: profile?.locale ?? 'en-IN');
    final current = month.value;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Budgets'),
        actions: [
          if (wide && current != null)
            Padding(
              padding: const EdgeInsets.only(right: 8),
              child: FilledButton.icon(
                onPressed: () => _openForm(current),
                icon: const Icon(Icons.add),
                label: const Text('Add budget'),
              ),
            ),
          const AccountMenuButton(),
        ],
      ),
      floatingActionButton: wide || current == null
          ? null
          : FloatingActionButton(
              tooltip: 'Add budget',
              onPressed: () => _openForm(current),
              child: const Icon(Icons.add),
            ),
      body: Align(
        alignment: Alignment.topCenter,
        child: ConstrainedBox(
          constraints: const BoxConstraints(
            maxWidth: AppLayout.contentMaxWidth,
          ),
          child: ListView(
            padding: const EdgeInsets.fromLTRB(
              AppSpacing.lg,
              0,
              AppSpacing.lg,
              88,
            ),
            children: [
              MonthSwitcher(
                month: _month,
                onChanged: (value) => setState(() => _month = value),
              ),
              ...switch (month) {
                AsyncData(:final value) => [
                  if (value.overall != null)
                    Reveal(
                      child: _BudgetCard(
                        budget: value.overall!,
                        money: money,
                        onEdit: () => _openForm(value, budget: value.overall),
                        onDelete: () => _delete(value.overall!),
                      ),
                    )
                  else
                    OutlinedButton.icon(
                      onPressed: () => _openForm(value),
                      icon: const Icon(Icons.add),
                      label: const Text('Set an overall budget'),
                    ),
                  const SizedBox(height: AppSpacing.lg),
                  if (value.items.isEmpty)
                    const EmptyState(
                      icon: Icons.pie_chart_outline,
                      title: 'Set limits by category',
                      message:
                          'No category budgets for this month. Add one to see '
                          'how your spending compares.',
                    )
                  else
                    CardGrid(
                      children: [
                        for (final (index, budget) in value.items.indexed)
                          Reveal(
                            order: index + 1,
                            child: _BudgetCard(
                              budget: budget,
                              money: money,
                              onEdit: () => _openForm(value, budget: budget),
                              onDelete: () => _delete(budget),
                            ),
                          ),
                      ],
                    ),
                ],
                AsyncError(:final error) => [
                  ErrorBanner(
                    message: error is ApiException
                        ? error.message
                        : 'Budgets could not be loaded.',
                  ),
                ],
                _ => [const Center(child: CircularProgressIndicator())],
              },
            ],
          ),
        ),
      ),
    );
  }
}

class _BudgetCard extends StatelessWidget {
  const _BudgetCard({
    required this.budget,
    required this.money,
    required this.onEdit,
    required this.onDelete,
  });

  final Budget budget;
  final String Function(String amount) money;
  final VoidCallback onEdit;
  final VoidCallback onDelete;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final name = budget.categoryName ?? 'Overall budget';
    final over = budget.remaining.startsWith('-');
    final left = over
        ? '${money(budget.remaining.substring(1))} over'
        : '${money(budget.remaining)} left';
    return Card(
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onEdit,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(
            AppSpacing.lg,
            AppSpacing.md,
            AppSpacing.xs,
            AppSpacing.lg,
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  if (budget.categoryId != null)
                    CategoryAvatar(
                      icon: budget.categoryIcon,
                      color: budget.categoryColor,
                      size: 44,
                    )
                  else
                    ExcludeSemantics(
                      child: Container(
                        width: 44,
                        height: 44,
                        decoration: BoxDecoration(
                          color: scheme.primaryContainer,
                          borderRadius: BorderRadius.circular(14),
                        ),
                        child: Icon(
                          Icons.account_balance_wallet_outlined,
                          color: scheme.onPrimaryContainer,
                        ),
                      ),
                    ),
                  const SizedBox(width: AppSpacing.md),
                  Expanded(
                    child: Text(name, style: theme.textTheme.titleMedium),
                  ),
                  PopupMenuButton<String>(
                    tooltip: 'Actions for $name',
                    onSelected: (action) =>
                        action == 'edit' ? onEdit() : onDelete(),
                    itemBuilder: (context) => const [
                      PopupMenuItem(value: 'edit', child: Text('Edit')),
                      PopupMenuItem(value: 'delete', child: Text('Delete')),
                    ],
                  ),
                ],
              ),
              const SizedBox(height: AppSpacing.md),
              Padding(
                padding: const EdgeInsetsDirectional.only(end: AppSpacing.md),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    // What was spent stands out; the limit and what is left
                    // follow in one line, as one sentence.
                    Text.rich(
                      TextSpan(
                        children: [
                          TextSpan(
                            text: money(budget.spent),
                            style: theme.textTheme.titleMedium?.copyWith(
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                          TextSpan(text: ' of ${money(budget.amount)} · $left'),
                        ],
                      ),
                    ),
                    const SizedBox(height: AppSpacing.sm),
                    StatusProgress(
                      percent: budget.percentUsed,
                      status: budget.status,
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Add a budget for a main expense category (or the overall one), or edit
/// this month's amount and repetition.
class _BudgetDialog extends ConsumerStatefulWidget {
  const _BudgetDialog({
    required this.month,
    required this.current,
    this.budget,
  });

  final String month;
  final BudgetMonth current;
  final Budget? budget;

  @override
  ConsumerState<_BudgetDialog> createState() => _BudgetDialogState();
}

class _BudgetDialogState extends ConsumerState<_BudgetDialog> {
  static const String _overall = 'overall';

  final _formKey = GlobalKey<FormState>();
  late final _amount = TextEditingController(text: widget.budget?.amount);
  late bool _repeats = widget.budget?.repeatsMonthly ?? true;
  String? _target;
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _amount.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (_busy || !_formKey.currentState!.validate()) {
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    final api = ref.read(budgetsApiProvider);
    final amount = MoneyInput.tryParse(_amount.text)!.toStringAsFixed(2);
    try {
      final existing = widget.budget;
      if (existing == null) {
        await api.create({
          'month': widget.month,
          'amount': amount,
          'repeats_monthly': _repeats,
          if (_target != _overall) 'category_id': _target,
        });
      } else {
        await api.update(existing.id, {
          'amount': amount,
          'repeats_monthly': _repeats,
        });
      }
      if (mounted) {
        Navigator.of(context).pop(true);
      }
    } on ApiException catch (error) {
      if (mounted) {
        setState(() {
          _busy = false;
          _error = error.fieldErrors.values.firstOrNull ?? error.message;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final editing = widget.budget != null;
    final taken = {for (final b in widget.current.items) b.categoryId};
    final categories = (ref.watch(categoriesProvider).value ?? const [])
        .where(
          (c) =>
              c.kind == 'expense' &&
              c.parentId == null &&
              !c.isArchived &&
              !taken.contains(c.id),
        )
        .toList();
    final currency =
        ref.watch(currentProfileProvider).value?.baseCurrency ?? 'INR';

    return AlertDialog(
      // Scrolls when large text makes it taller than the screen (T-408).
      scrollable: true,
      title: Text(
        editing
            ? 'Edit budget for ${Months.label(widget.month)}'
            : 'New budget for ${Months.label(widget.month)}',
      ),
      content: SizedBox(
        width: AppLayout.panelMaxWidth,
        child: Form(
          key: _formKey,
          autovalidateMode: AutovalidateMode.onUserInteractionIfError,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (!editing) ...[
                DropdownButtonFormField<String>(
                  initialValue: _target,
                  isExpanded: true,
                  decoration: const InputDecoration(labelText: 'For'),
                  validator: (value) =>
                      value == null ? 'Choose what it is for.' : null,
                  items: [
                    if (widget.current.overall == null)
                      const DropdownMenuItem(
                        value: _overall,
                        child: Text('All spending (overall budget)'),
                      ),
                    for (final c in categories)
                      DropdownMenuItem(value: c.id, child: Text(c.name)),
                  ],
                  onChanged: (value) => setState(() => _target = value),
                ),
                const SizedBox(height: 16),
              ],
              TextFormField(
                controller: _amount,
                autofocus: editing,
                keyboardType: const TextInputType.numberWithOptions(
                  decimal: true,
                ),
                validator: MoneyInput.validate,
                decoration: InputDecoration(
                  labelText: 'Monthly limit',
                  prefixText: MoneyFormat.symbol(currency),
                ),
              ),
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Repeat every month'),
                value: _repeats,
                onChanged: (value) => setState(() => _repeats = value),
              ),
              if (_error != null) ...[
                const SizedBox(height: 8),
                ErrorBanner(message: _error!),
              ],
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: _busy ? null : () => Navigator.of(context).pop(false),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: _busy ? null : _save,
          child: const Text('Save'),
        ),
      ],
    );
  }
}
