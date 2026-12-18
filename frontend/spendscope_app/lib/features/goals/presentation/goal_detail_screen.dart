import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/core/layout/app_layout.dart';
import 'package:spendscope_app/core/money/money.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/widgets/empty_state.dart';
import 'package:spendscope_app/core/widgets/error_banner.dart';
import 'package:spendscope_app/core/widgets/status_progress.dart';
import 'package:spendscope_app/features/dashboard/data/analytics_api.dart';
import 'package:spendscope_app/features/goals/data/goals_api.dart';
import 'package:spendscope_app/features/goals/presentation/goals_screen.dart';
import 'package:spendscope_app/features/profile/presentation/current_profile.dart';

enum _Action { edit, pause, resume, cancel, delete }

/// One goal: progress, adding or withdrawing money, and its history (T-306).
class GoalDetailScreen extends ConsumerStatefulWidget {
  const GoalDetailScreen({super.key, required this.goalId});

  final String goalId;

  @override
  ConsumerState<GoalDetailScreen> createState() => _GoalDetailScreenState();
}

class _GoalDetailScreenState extends ConsumerState<GoalDetailScreen> {
  late Future<(Goal, List<Contribution>)> _data = _load();

  GoalsApi get _api => ref.read(goalsApiProvider);

  Future<(Goal, List<Contribution>)> _load() async =>
      (await _api.get(widget.goalId), await _api.contributions(widget.goalId));

  void _reload() {
    ref
      ..invalidate(goalsProvider)
      ..invalidate(dashboardProvider);
    setState(() {
      _data = _load();
    });
  }

  Future<void> _run(Future<void> Function() action, [String? done]) async {
    final messenger = ScaffoldMessenger.of(context);
    try {
      await action();
      _reload();
      if (done != null) {
        messenger.showSnackBar(SnackBar(content: Text(done)));
      }
    } on ApiException catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(error.message)));
    }
  }

  Future<void> _money(Goal goal, {required bool withdraw}) async {
    final changed = await showDialog<bool>(
      context: context,
      builder: (context) => _MoneyDialog(goal: goal, withdraw: withdraw),
    );
    if (changed ?? false) {
      _reload();
    }
  }

  Future<void> _onAction(Goal goal, _Action action) async {
    switch (action) {
      case _Action.edit:
        final saved = await showDialog<bool>(
          context: context,
          builder: (context) => GoalDialog(goal: goal),
        );
        if (saved ?? false) {
          _reload();
        }
      case _Action.pause:
        await _run(
          () => _api.update(goal.id, {'status': 'paused'}),
          'Goal paused',
        );
      case _Action.resume:
        await _run(
          () => _api.update(goal.id, {'status': 'active'}),
          'Goal resumed',
        );
      case _Action.cancel:
        await _run(
          () => _api.update(goal.id, {'status': 'cancelled'}),
          'Goal cancelled',
        );
      case _Action.delete:
        final messenger = ScaffoldMessenger.of(context);
        try {
          await _api.delete(goal.id);
          ref.invalidate(goalsProvider);
          messenger.showSnackBar(
            SnackBar(content: Text('${goal.name} deleted')),
          );
          if (mounted) {
            context.go(AppRoutes.goals);
          }
        } on ApiException catch (error) {
          messenger.showSnackBar(SnackBar(content: Text(error.message)));
        }
    }
  }

  @override
  Widget build(BuildContext context) {
    final locale = ref.watch(currentProfileProvider).value?.locale ?? 'en-IN';
    return FutureBuilder<(Goal, List<Contribution>)>(
      future: _data,
      builder: (context, snapshot) {
        final goal = snapshot.data?.$1;
        // A top-aligned page: FormPage centres its content, which suits
        // sign-in forms but left a large gap above the goal on phones.
        return Scaffold(
          appBar: AppBar(
            leading: BackButton(onPressed: () => context.go(AppRoutes.goals)),
            title: Text(goal?.name ?? 'Goal'),
            actions: [
              if (goal != null)
                PopupMenuButton<_Action>(
                  tooltip: 'Goal actions',
                  onSelected: (action) => _onAction(goal, action),
                  itemBuilder: (context) => [
                    const PopupMenuItem(
                      value: _Action.edit,
                      child: Text('Edit'),
                    ),
                    if (goal.status == 'paused' || goal.status == 'cancelled')
                      const PopupMenuItem(
                        value: _Action.resume,
                        child: Text('Reactivate'),
                      )
                    else
                      const PopupMenuItem(
                        value: _Action.pause,
                        child: Text('Pause'),
                      ),
                    if (goal.status != 'cancelled')
                      const PopupMenuItem(
                        value: _Action.cancel,
                        child: Text('Cancel goal'),
                      ),
                    const PopupMenuItem(
                      value: _Action.delete,
                      child: Text('Delete'),
                    ),
                  ],
                ),
            ],
          ),
          body: Align(
            alignment: Alignment.topCenter,
            child: ConstrainedBox(
              constraints: const BoxConstraints(
                maxWidth: AppLayout.singleColumnMaxWidth,
              ),
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  if (snapshot.hasError)
                    ErrorBanner(
                      message: snapshot.error is ApiException
                          ? (snapshot.error! as ApiException).message
                          : 'This goal could not be loaded.',
                    )
                  else if (goal == null)
                    const Center(child: CircularProgressIndicator())
                  else
                    _details(goal, snapshot.data!.$2, locale),
                ],
              ),
            ),
          ),
        );
      },
    );
  }

  Widget _details(Goal goal, List<Contribution> history, String locale) {
    String money(String amount) =>
        Money.fromApi(amount, goal.currency).format(locale: locale);
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          '${money(goal.saved)} of ${money(goal.targetAmount)}',
          style: theme.textTheme.headlineSmall,
        ),
        if (goal.targetDate != null)
          Text('Target date: ${Dates.short(goal.targetDate!)}'),
        const SizedBox(height: 12),
        StatusProgress(percent: goal.percent, status: goal.status),
        const SizedBox(height: 16),
        Row(
          children: [
            Expanded(
              child: FilledButton.icon(
                onPressed: goal.status == 'cancelled'
                    ? null
                    : () => _money(goal, withdraw: false),
                icon: const Icon(Icons.add),
                label: const Text('Add money'),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: OutlinedButton.icon(
                onPressed: goal.saved == '0.00'
                    ? null
                    : () => _money(goal, withdraw: true),
                icon: const Icon(Icons.remove),
                label: const Text('Withdraw'),
              ),
            ),
          ],
        ),
        const SizedBox(height: 24),
        Semantics(
          header: true,
          child: Text('History', style: theme.textTheme.titleMedium),
        ),
        if (history.isEmpty)
          const EmptyState(
            icon: Icons.history,
            title: 'Nothing saved yet',
            message:
                'Money you add to this goal, or take out of it, shows here.',
          ),
        for (final c in history)
          ListTile(
            contentPadding: EdgeInsets.zero,
            title: Text(
              c.amount.startsWith('-')
                  ? 'Withdrew ${money(c.amount.substring(1))}'
                  : 'Added ${money(c.amount)}',
            ),
            subtitle: Text([Dates.short(c.contributedOn), ?c.note].join(' · ')),
            trailing: IconButton(
              tooltip: 'Remove this entry',
              icon: const Icon(Icons.delete_outline),
              onPressed: () => _run(
                () => _api.deleteContribution(goal.id, c.id),
                'Entry removed',
              ),
            ),
          ),
      ],
    );
  }
}

class _MoneyDialog extends ConsumerStatefulWidget {
  const _MoneyDialog({required this.goal, required this.withdraw});

  final Goal goal;
  final bool withdraw;

  @override
  ConsumerState<_MoneyDialog> createState() => _MoneyDialogState();
}

class _MoneyDialogState extends ConsumerState<_MoneyDialog> {
  final _formKey = GlobalKey<FormState>();
  final _amount = TextEditingController();
  final _note = TextEditingController();
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _amount.dispose();
    _note.dispose();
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
    final amount = MoneyInput.tryParse(_amount.text)!.toStringAsFixed(2);
    final note = _note.text.trim();
    try {
      await ref
          .read(goalsApiProvider)
          .contribute(
            widget.goal.id,
            amount: widget.withdraw ? '-$amount' : amount,
            on: Dates.today(),
            note: note.isEmpty ? null : note,
          );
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
    return AlertDialog(
      // Scrolls when large text makes it taller than the screen (T-408).
      scrollable: true,
      title: Text(widget.withdraw ? 'Withdraw money' : 'Add money'),
      content: SizedBox(
        width: AppLayout.panelMaxWidth,
        child: Form(
          key: _formKey,
          autovalidateMode: AutovalidateMode.onUserInteractionIfError,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              TextFormField(
                controller: _amount,
                autofocus: true,
                keyboardType: const TextInputType.numberWithOptions(
                  decimal: true,
                ),
                validator: MoneyInput.validate,
                decoration: InputDecoration(
                  labelText: 'Amount',
                  prefixText: MoneyFormat.symbol(widget.goal.currency),
                ),
              ),
              const SizedBox(height: 16),
              TextFormField(
                controller: _note,
                maxLength: 200,
                decoration: const InputDecoration(labelText: 'Note (optional)'),
              ),
              if (_error != null) ErrorBanner(message: _error!),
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
          child: Text(widget.withdraw ? 'Withdraw' : 'Add'),
        ),
      ],
    );
  }
}
