import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/layout/app_layout.dart';
import 'package:spendscope_app/core/money/money.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/widgets/empty_state.dart';
import 'package:spendscope_app/core/widgets/error_banner.dart';
import 'package:spendscope_app/features/auth/presentation/widgets/account_menu_button.dart';
import 'package:spendscope_app/features/income_sources/data/income_sources_api.dart';
import 'package:spendscope_app/features/profile/presentation/current_profile.dart';

enum _Action { edit, deactivate, activate, delete }

/// Income source management (T-208). Amounts are optional (decision D-20).
class IncomeSourcesScreen extends ConsumerWidget {
  const IncomeSourcesScreen({super.key});

  Future<void> _run(
    BuildContext context,
    WidgetRef ref,
    Future<void> Function() action,
    String done,
  ) async {
    final messenger = ScaffoldMessenger.of(context);
    try {
      await action();
      ref.invalidate(incomeSourcesProvider);
      messenger.showSnackBar(SnackBar(content: Text(done)));
    } on ApiException catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(error.message)));
    }
  }

  Future<void> _openForm(
    BuildContext context,
    WidgetRef ref, {
    IncomeSource? source,
  }) async {
    final saved = await showDialog<bool>(
      context: context,
      builder: (context) => _IncomeSourceDialog(source: source),
    );
    if (saved ?? false) {
      ref.invalidate(incomeSourcesProvider);
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final wide = MediaQuery.sizeOf(context).width >= AppLayout.compactMaxWidth;
    final sources = ref.watch(incomeSourcesProvider);
    final profile = ref.watch(currentProfileProvider).value;
    final api = ref.read(incomeSourcesApiProvider);

    String? amountLabel(IncomeSource s) {
      if (s.expectedAmount == null || profile == null) {
        return null;
      }
      final amount = Money.fromApi(
        s.expectedAmount!,
        profile.baseCurrency,
      ).format(locale: profile.locale);
      final frequency = incomeFrequencyLabels[s.expectedFrequency];
      return frequency == null ? amount : '$amount ${frequency.toLowerCase()}';
    }

    Widget tile(IncomeSource s) {
      final details = [
        incomeKindLabels[s.kind] ?? s.kind,
        ?amountLabel(s),
        if (s.payDay != null) 'pay day ${s.payDay}',
        if (!s.isActive) 'inactive',
      ].join(' · ');
      return ListTile(
        leading: Icon(
          s.isActive ? Icons.payments_outlined : Icons.pause_circle_outline,
        ),
        title: Text(s.name),
        subtitle: Text(details),
        onTap: () => _openForm(context, ref, source: s),
        trailing: PopupMenuButton<_Action>(
          tooltip: 'Actions for ${s.name}',
          onSelected: (action) => switch (action) {
            _Action.edit => _openForm(context, ref, source: s),
            _Action.deactivate => _run(
              context,
              ref,
              () => api.update(s.id, {'is_active': false}),
              '${s.name} marked inactive',
            ),
            _Action.activate => _run(
              context,
              ref,
              () => api.update(s.id, {'is_active': true}),
              '${s.name} marked active',
            ),
            _Action.delete => _run(
              context,
              ref,
              () => api.delete(s.id),
              '${s.name} deleted',
            ),
          },
          itemBuilder: (context) => [
            const PopupMenuItem(value: _Action.edit, child: Text('Edit')),
            if (s.isActive)
              const PopupMenuItem(
                value: _Action.deactivate,
                child: Text('Mark inactive'),
              )
            else
              const PopupMenuItem(
                value: _Action.activate,
                child: Text('Mark active'),
              ),
            const PopupMenuItem(value: _Action.delete, child: Text('Delete')),
          ],
        ),
      );
    }

    return Scaffold(
      appBar: AppBar(
        title: const Text('Income sources'),
        actions: [
          if (wide)
            Padding(
              padding: const EdgeInsets.only(right: 8),
              child: FilledButton.icon(
                onPressed: () => _openForm(context, ref),
                icon: const Icon(Icons.add),
                label: const Text('Add income source'),
              ),
            ),
          const AccountMenuButton(),
        ],
      ),
      floatingActionButton: wide
          ? null
          : FloatingActionButton(
              tooltip: 'Add income source',
              onPressed: () => _openForm(context, ref),
              child: const Icon(Icons.add),
            ),
      body: Align(
        alignment: Alignment.topCenter,
        child: ConstrainedBox(
          constraints: const BoxConstraints(
            maxWidth: AppLayout.singleColumnMaxWidth + 160,
          ),
          child: switch (sources) {
            AsyncData(:final value) when value.isEmpty => const EmptyState(
              icon: Icons.work_outline,
              title: 'Where your money comes from',
              message:
                  'No income sources yet. Add your salary or other income to '
                  'see where your money comes from.',
            ),
            AsyncData(:final value) => ListView(
              padding: const EdgeInsets.only(bottom: 88),
              children: [for (final s in value) tile(s)],
            ),
            AsyncError(:final error) => Padding(
              padding: const EdgeInsets.all(16),
              child: ErrorBanner(
                message: error is ApiException
                    ? error.message
                    : 'Income sources could not be loaded.',
              ),
            ),
            _ => const Center(child: CircularProgressIndicator()),
          },
        ),
      ),
    );
  }
}

class _IncomeSourceDialog extends ConsumerStatefulWidget {
  const _IncomeSourceDialog({this.source});

  final IncomeSource? source;

  @override
  ConsumerState<_IncomeSourceDialog> createState() =>
      _IncomeSourceDialogState();
}

class _IncomeSourceDialogState extends ConsumerState<_IncomeSourceDialog> {
  final _formKey = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.source?.name);
  late final _amount = TextEditingController(
    text: widget.source?.expectedAmount,
  );
  late final _payDay = TextEditingController(
    text: widget.source?.payDay?.toString(),
  );
  late String _kind = widget.source?.kind ?? 'salary';
  late String? _frequency = widget.source?.expectedFrequency;
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    _amount.dispose();
    _payDay.dispose();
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
    final amount = MoneyInput.tryParse(_amount.text);
    final fields = <String, Object?>{
      'name': _name.text.trim(),
      'kind': _kind,
      'expected_amount': amount?.toStringAsFixed(2),
      'expected_frequency': _frequency,
      'pay_day': int.tryParse(_payDay.text.trim()),
    };
    final api = ref.read(incomeSourcesApiProvider);
    try {
      final existing = widget.source;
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
      title: Text(
        widget.source == null ? 'New income source' : 'Edit income source',
      ),
      content: SizedBox(
        width: AppLayout.panelMaxWidth,
        child: Form(
          key: _formKey,
          autovalidateMode: AutovalidateMode.onUserInteractionIfError,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                TextFormField(
                  controller: _name,
                  autofocus: true,
                  textCapitalization: TextCapitalization.words,
                  validator: (value) {
                    final name = (value ?? '').trim();
                    if (name.isEmpty) {
                      return 'Enter a name, like "Day job".';
                    }
                    return name.length > 100
                        ? 'Use at most 100 characters.'
                        : null;
                  },
                  decoration: const InputDecoration(labelText: 'Name'),
                ),
                const SizedBox(height: 16),
                DropdownButtonFormField<String>(
                  initialValue: _kind,
                  decoration: const InputDecoration(labelText: 'Kind'),
                  items: [
                    for (final MapEntry(:key, :value)
                        in incomeKindLabels.entries)
                      DropdownMenuItem(value: key, child: Text(value)),
                  ],
                  onChanged: (value) => setState(() => _kind = value!),
                ),
                const SizedBox(height: 16),
                TextFormField(
                  controller: _amount,
                  keyboardType: const TextInputType.numberWithOptions(
                    decimal: true,
                  ),
                  validator: (value) =>
                      MoneyInput.validate(value, required: false),
                  decoration: InputDecoration(
                    labelText: 'Expected amount (optional)',
                    prefixText: MoneyFormat.symbol(currency),
                  ),
                ),
                const SizedBox(height: 16),
                DropdownButtonFormField<String?>(
                  initialValue: _frequency,
                  decoration: const InputDecoration(
                    labelText: 'How often (optional)',
                  ),
                  items: [
                    const DropdownMenuItem<String?>(child: Text('Not set')),
                    for (final MapEntry(:key, :value)
                        in incomeFrequencyLabels.entries)
                      DropdownMenuItem<String?>(value: key, child: Text(value)),
                  ],
                  onChanged: (value) => setState(() => _frequency = value),
                ),
                const SizedBox(height: 16),
                TextFormField(
                  controller: _payDay,
                  keyboardType: TextInputType.number,
                  inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                  validator: (value) {
                    final text = (value ?? '').trim();
                    if (text.isEmpty) {
                      return null;
                    }
                    final day = int.tryParse(text);
                    return day == null || day < 1 || day > 31
                        ? 'Enter a day from 1 to 31.'
                        : null;
                  },
                  decoration: const InputDecoration(
                    labelText: 'Pay day of the month (optional)',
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
