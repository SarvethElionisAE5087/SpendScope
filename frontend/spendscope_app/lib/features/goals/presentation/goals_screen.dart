import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/core/layout/app_layout.dart';
import 'package:spendscope_app/core/money/money.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/theme/app_spacing.dart';
import 'package:spendscope_app/core/widgets/empty_state.dart';
import 'package:spendscope_app/core/widgets/error_banner.dart';
import 'package:spendscope_app/core/widgets/responsive.dart';
import 'package:spendscope_app/core/widgets/reveal.dart';
import 'package:spendscope_app/core/widgets/status_progress.dart';
import 'package:spendscope_app/features/auth/presentation/widgets/account_menu_button.dart';
import 'package:spendscope_app/features/goals/data/goals_api.dart';
import 'package:spendscope_app/features/profile/presentation/current_profile.dart';

/// Savings goals with progress (T-306). Tap a goal to add or withdraw money.
class GoalsScreen extends ConsumerWidget {
  const GoalsScreen({super.key});

  Future<void> _add(BuildContext context, WidgetRef ref) async {
    final saved = await showDialog<bool>(
      context: context,
      builder: (context) => const GoalDialog(),
    );
    if (saved ?? false) {
      ref.invalidate(goalsProvider);
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final wide = MediaQuery.sizeOf(context).width >= AppLayout.compactMaxWidth;
    final goals = ref.watch(goalsProvider);
    final locale = ref.watch(currentProfileProvider).value?.locale ?? 'en-IN';

    return Scaffold(
      appBar: AppBar(
        title: const Text('Savings goals'),
        actions: [
          if (wide)
            Padding(
              padding: const EdgeInsets.only(right: 8),
              child: FilledButton.icon(
                onPressed: () => _add(context, ref),
                icon: const Icon(Icons.add),
                label: const Text('Add goal'),
              ),
            ),
          const AccountMenuButton(),
        ],
      ),
      floatingActionButton: wide
          ? null
          : FloatingActionButton(
              tooltip: 'Add goal',
              onPressed: () => _add(context, ref),
              child: const Icon(Icons.add),
            ),
      body: Align(
        alignment: Alignment.topCenter,
        child: ConstrainedBox(
          constraints: const BoxConstraints(
            maxWidth: AppLayout.contentMaxWidth,
          ),
          child: switch (goals) {
            AsyncData(:final value) when value.isEmpty => const EmptyState(
              icon: Icons.savings_outlined,
              title: 'Start a savings goal',
              message:
                  'No savings goals yet. Add one, such as an emergency fund, '
                  'and track how close you are.',
            ),
            AsyncData(:final value) => ListView(
              padding: const EdgeInsets.fromLTRB(
                AppSpacing.lg,
                AppSpacing.md,
                AppSpacing.lg,
                88,
              ),
              children: [
                CardGrid(
                  children: [
                    for (final (index, goal) in value.indexed)
                      Reveal(
                        order: index,
                        child: _GoalCard(
                          goal: goal,
                          locale: locale,
                          onTap: () => context.go(AppRoutes.goal(goal.id)),
                        ),
                      ),
                  ],
                ),
              ],
            ),
            AsyncError(:final error) => Padding(
              padding: const EdgeInsets.all(16),
              child: ErrorBanner(
                message: error is ApiException
                    ? error.message
                    : 'Goals could not be loaded.',
              ),
            ),
            _ => const Center(child: CircularProgressIndicator()),
          },
        ),
      ),
    );
  }
}

class _GoalCard extends StatelessWidget {
  const _GoalCard({
    required this.goal,
    required this.locale,
    required this.onTap,
  });

  final Goal goal;
  final String locale;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    String money(String amount) =>
        Money.fromApi(amount, goal.currency).format(locale: locale);
    final by = goal.targetDate == null
        ? ''
        : ' · by ${Dates.short(goal.targetDate!)}';
    final (icon, background, foreground) = switch (goal.status) {
      'achieved' => (
        Icons.emoji_events_outlined,
        scheme.primaryContainer,
        scheme.onPrimaryContainer,
      ),
      'paused' || 'cancelled' => (
        Icons.pause_circle_outline,
        scheme.surfaceContainerHighest,
        scheme.onSurfaceVariant,
      ),
      _ => (
        Icons.savings_outlined,
        scheme.secondaryContainer,
        scheme.onSecondaryContainer,
      ),
    };
    return Card(
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.lg),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  ExcludeSemantics(
                    child: Container(
                      width: 44,
                      height: 44,
                      decoration: BoxDecoration(
                        color: background,
                        borderRadius: BorderRadius.circular(14),
                      ),
                      child: Icon(icon, color: foreground),
                    ),
                  ),
                  const SizedBox(width: AppSpacing.md),
                  Expanded(
                    child: Text(goal.name, style: theme.textTheme.titleMedium),
                  ),
                ],
              ),
              const SizedBox(height: AppSpacing.md),
              // What is saved stands out; the target and date follow in one
              // line, as one sentence.
              Text.rich(
                TextSpan(
                  children: [
                    TextSpan(
                      text: money(goal.saved),
                      style: theme.textTheme.titleMedium?.copyWith(
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    TextSpan(text: ' of ${money(goal.targetAmount)}$by'),
                  ],
                ),
              ),
              const SizedBox(height: AppSpacing.sm),
              StatusProgress(percent: goal.percent, status: goal.status),
            ],
          ),
        ),
      ),
    );
  }
}

/// Add a goal, or edit one's name, target and date.
class GoalDialog extends ConsumerStatefulWidget {
  const GoalDialog({super.key, this.goal});

  final Goal? goal;

  @override
  ConsumerState<GoalDialog> createState() => _GoalDialogState();
}

class _GoalDialogState extends ConsumerState<GoalDialog> {
  final _formKey = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.goal?.name);
  late final _target = TextEditingController(text: widget.goal?.targetAmount);
  late DateTime? _date = widget.goal?.targetDate;
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    _target.dispose();
    super.dispose();
  }

  Future<void> _pickDate() async {
    final today = Dates.today();
    final picked = await showDatePicker(
      context: context,
      initialDate: _date ?? today.add(const Duration(days: 365)),
      firstDate: today,
      lastDate: DateTime(2100),
    );
    if (picked != null) {
      setState(() => _date = picked);
    }
  }

  Future<void> _save() async {
    if (_busy || !_formKey.currentState!.validate()) {
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    final fields = <String, Object?>{
      'name': _name.text.trim(),
      'target_amount': MoneyInput.tryParse(_target.text)!.toStringAsFixed(2),
      'target_date': _date == null ? null : Dates.toApi(_date!),
    };
    final api = ref.read(goalsApiProvider);
    try {
      final existing = widget.goal;
      if (existing == null) {
        fields.removeWhere((_, value) => value == null);
        await api.create(fields);
      } else {
        await api.update(existing.id, fields);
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
    final currency =
        ref.watch(currentProfileProvider).value?.baseCurrency ?? 'INR';
    return AlertDialog(
      // Scrolls when large text makes it taller than the screen (T-408).
      scrollable: true,
      title: Text(widget.goal == null ? 'New savings goal' : 'Edit goal'),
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
                controller: _name,
                autofocus: true,
                textCapitalization: TextCapitalization.sentences,
                validator: (value) {
                  final name = (value ?? '').trim();
                  if (name.isEmpty) {
                    return 'Enter a name, like "Emergency fund".';
                  }
                  return name.length > 100
                      ? 'Use at most 100 characters.'
                      : null;
                },
                decoration: const InputDecoration(labelText: 'Name'),
              ),
              const SizedBox(height: 16),
              TextFormField(
                controller: _target,
                keyboardType: const TextInputType.numberWithOptions(
                  decimal: true,
                ),
                validator: MoneyInput.validate,
                decoration: InputDecoration(
                  labelText: 'Target amount',
                  prefixText: MoneyFormat.symbol(currency),
                ),
              ),
              const SizedBox(height: 16),
              InkWell(
                onTap: _pickDate,
                child: InputDecorator(
                  decoration: InputDecoration(
                    labelText: 'Target date (optional)',
                    suffixIcon: _date == null
                        ? const Icon(Icons.calendar_today_outlined)
                        : IconButton(
                            tooltip: 'Clear the date',
                            icon: const Icon(Icons.close),
                            onPressed: () => setState(() => _date = null),
                          ),
                  ),
                  child: Text(_date == null ? 'None' : Dates.short(_date!)),
                ),
              ),
              if (_error != null) ...[
                const SizedBox(height: 16),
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
