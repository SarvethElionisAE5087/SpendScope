import 'dart:typed_data';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/core/layout/app_layout.dart';
import 'package:spendscope_app/core/money/money.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/network/idempotency.dart';
import 'package:spendscope_app/core/widgets/error_banner.dart';
import 'package:spendscope_app/core/widgets/form_page.dart';
import 'package:spendscope_app/core/widgets/submit_button.dart';
import 'package:spendscope_app/features/assistant/data/assistant_api.dart';
import 'package:spendscope_app/features/categories/data/categories_api.dart';
import 'package:spendscope_app/features/income_sources/data/income_sources_api.dart';
import 'package:spendscope_app/features/profile/presentation/current_profile.dart';
import 'package:spendscope_app/features/receipts/data/receipts_api.dart';
import 'package:spendscope_app/features/receipts/presentation/receipt_review_parts.dart';
import 'package:spendscope_app/features/receipts/presentation/scan_receipt_screen.dart';
import 'package:spendscope_app/features/transactions/data/transactions_api.dart';
import 'package:spendscope_app/features/transactions/presentation/transaction_list_controller.dart';

/// Add or edit a transaction (T-207). With [transactionId] it edits, offers
/// delete with undo, and sends only the fields that changed.
///
/// With [receiptId] it reviews a scanned receipt (T-510): the fields start
/// with what the server read, the image and any warnings are shown, and Save
/// confirms the receipt, which creates the transaction and links it.
///
/// With [draft] it checks a transaction the AI assistant drafted (T-522): the
/// fields start with the draft, and Save confirms it, which creates the
/// transaction. It then returns to the chat with `true`.
class TransactionFormScreen extends ConsumerStatefulWidget {
  const TransactionFormScreen({
    super.key,
    this.transactionId,
    this.receiptId,
    this.draft,
  }) : assert(
         (transactionId == null ? 0 : 1) +
                 (receiptId == null ? 0 : 1) +
                 (draft == null ? 0 : 1) <=
             1,
       );

  final String? transactionId;
  final String? receiptId;
  final AssistantDraft? draft;

  @override
  ConsumerState<TransactionFormScreen> createState() =>
      _TransactionFormScreenState();
}

class _TransactionFormScreenState extends ConsumerState<TransactionFormScreen> {
  final _formKey = GlobalKey<FormState>();
  final _amount = TextEditingController();
  final _merchant = TextEditingController();
  final _note = TextEditingController();

  /// One key per form, so retrying a failed save never creates a duplicate.
  final String _idempotencyKey = newIdempotencyKey();

  Future<Transaction?>? _loading;
  Transaction? _original;
  String _type = 'expense';
  DateTime _date = Dates.today();
  String? _categoryId;
  String? _sourceId;
  String? _paymentMethod;
  bool _busy = false;
  String? _error;
  Map<String, String> _fieldErrors = const {};
  List<String> _warnings = const [];
  Future<Uint8List>? _receiptImage;

  bool get _editing => widget.transactionId != null;
  bool get _reviewing => widget.receiptId != null;
  bool get _fromDraft => widget.draft != null;
  TransactionsApi get _api => ref.read(transactionsApiProvider);
  ReceiptsApi get _receipts => ref.read(receiptsApiProvider);

  @override
  void initState() {
    super.initState();
    _loading = _editing
        ? _load()
        : _reviewing
        ? _loadReceipt()
        : _fromDraft
        ? _loadDraft()
        : Future.value();
  }

  @override
  void dispose() {
    _amount.dispose();
    _merchant.dispose();
    _note.dispose();
    super.dispose();
  }

  Future<Transaction?> _load() async {
    final t = await _api.get(widget.transactionId!);
    _type = t.type;
    _date = t.occurredOn;
    _categoryId = t.category?.id;
    _sourceId = t.incomeSource?.id;
    _paymentMethod = t.paymentMethod;
    _amount.text = t.amount.toApi();
    _merchant.text = t.merchant ?? '';
    _note.text = t.note ?? '';
    // The FutureBuilder redraws only the form; the app bar, with Delete,
    // must be redrawn here.
    if (mounted) {
      setState(() => _original = t);
    }
    return t;
  }

  /// Starts the form with what the server read from the receipt.
  Future<Transaction?> _loadReceipt() async {
    final id = widget.receiptId!;
    // Started now, shown later: until the preview listens, a failure (for
    // example no connection) must not count as an unhandled error.
    _receiptImage = _receipts.image(id)..ignore();
    final draft = ReceiptDraft.fromReceipt(await _receipts.get(id));
    _amount.text = draft.amount ?? '';
    _merchant.text = draft.merchant ?? '';
    _paymentMethod = draft.paymentMethod;
    _warnings = draft.warnings;
    final date = draft.date;
    if (date != null && !date.isAfter(Dates.today())) {
      _date = date;
    }
    return null;
  }

  /// Starts the form with what the assistant drafted. A note is never part of
  /// a draft (D-28); the user may add one here.
  Future<Transaction?> _loadDraft() {
    final draft = widget.draft!;
    _type = draft.type;
    _amount.text = draft.amount;
    _merchant.text = draft.merchant ?? '';
    _categoryId = draft.categoryId;
    if (!draft.occurredOn.isAfter(Dates.today())) {
      _date = draft.occurredOn;
    }
    return Future.value();
  }

  /// Reads the image again and waits on the scan screen.
  void _readAgain() => context.go(
    AppRoutes.scanReceipt,
    extra: ScanExistingReceipt(widget.receiptId!),
  );

  /// Back to where the form was opened from: the chat for a draft (with
  /// whether it was saved), otherwise the transactions.
  void _close([bool saved = false]) {
    if (!_fromDraft) {
      context.go(AppRoutes.transactions);
    } else if (context.canPop()) {
      context.pop(saved);
    } else {
      context.go(AppRoutes.assistant);
    }
  }

  void _clearFieldError(String field) {
    if (_fieldErrors.containsKey(field)) {
      setState(() => _fieldErrors = Map.of(_fieldErrors)..remove(field));
    }
  }

  String? _text(TextEditingController controller) {
    final value = controller.text.trim();
    return value.isEmpty ? null : value;
  }

  Map<String, Object?> _fields(String currency) => {
    'type': _type,
    'amount': Money(MoneyInput.tryParse(_amount.text)!, currency).toApi(),
    'occurred_on': Dates.toApi(_date),
    'category_id': _categoryId,
    'income_source_id': _type == 'income' ? _sourceId : null,
    'merchant': _text(_merchant),
    'note': _text(_note),
    'payment_method': _paymentMethod,
  };

  Future<void> _save(String currency) async {
    if (_busy || !_formKey.currentState!.validate()) {
      return;
    }
    final fields = _fields(currency);
    final messenger = ScaffoldMessenger.of(context);
    final list = ref.read(transactionListProvider.notifier);
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final original = _original;
      if (_reviewing) {
        fields.removeWhere((_, value) => value == null);
        await _receipts.confirm(widget.receiptId!, fields);
      } else if (_fromDraft) {
        fields.removeWhere((_, value) => value == null);
        await ref
            .read(assistantApiProvider)
            .confirmDraft(widget.draft!.id, fields);
      } else if (original == null) {
        fields.removeWhere((_, value) => value == null);
        await _api.create(fields, idempotencyKey: _idempotencyKey);
      } else {
        final before = original.toCreateFields();
        final changes = {
          for (final MapEntry(:key, :value) in fields.entries)
            if (before[key] != value) key: value,
        };
        if (changes.isNotEmpty) {
          await _api.update(original.id, changes);
        }
      }
      await list.refresh();
      final noun = _type == 'income' ? 'Income' : 'Expense';
      final done = _editing
          ? '$noun updated'
          : _reviewing
          ? '$noun added from the receipt'
          : _fromDraft
          ? '$noun added from the chat'
          : '$noun added';
      messenger.showSnackBar(SnackBar(content: Text(done)));
      if (mounted) {
        _close(true);
      }
    } on ApiException catch (error) {
      if (mounted) {
        setState(() {
          _fieldErrors = error.fieldErrors;
          _error = error.fieldErrors.isEmpty ? error.message : null;
        });
      }
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  /// Deletes at once; Undo recreates the transaction.
  Future<void> _delete() async {
    final original = _original!;
    final messenger = ScaffoldMessenger.of(context);
    final api = _api;
    final list = ref.read(transactionListProvider.notifier);
    setState(() => _busy = true);
    try {
      await api.delete(original.id);
    } on ApiException catch (error) {
      if (mounted) {
        setState(() {
          _busy = false;
          _error = error.message;
        });
      }
      return;
    }
    await list.refresh();
    messenger.showSnackBar(
      SnackBar(
        content: const Text('Transaction deleted'),
        action: SnackBarAction(
          label: 'Undo',
          onPressed: () async {
            await api.create(
              original.toCreateFields(),
              idempotencyKey: newIdempotencyKey(),
            );
            await list.refresh();
          },
        ),
      ),
    );
    if (mounted) {
      _close();
    }
  }

  Future<void> _pickDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _date,
      firstDate: DateTime(2000),
      lastDate: Dates.today().add(const Duration(days: 365)),
    );
    if (picked != null) {
      setState(() => _date = picked);
    }
  }

  @override
  Widget build(BuildContext context) {
    final profile = ref.watch(currentProfileProvider).value;
    final categories = ref.watch(categoriesProvider).value ?? const [];
    final sources = ref.watch(incomeSourcesProvider).value ?? const [];

    return FormPage(
      title: _editing
          ? 'Edit transaction'
          : _reviewing
          ? 'Check receipt'
          : _fromDraft
          ? 'Check draft'
          : 'Add transaction',
      maxWidth: AppLayout.singleColumnMaxWidth,
      leading: BackButton(onPressed: _close),
      actions: [
        if (_reviewing)
          IconButton(
            tooltip: 'Read the receipt again',
            icon: const Icon(Icons.refresh),
            onPressed: _busy ? null : _readAgain,
          ),
        if (_editing && _original != null)
          IconButton(
            tooltip: 'Delete',
            icon: const Icon(Icons.delete_outline),
            onPressed: _busy ? null : _delete,
          ),
      ],
      child: FutureBuilder<Transaction?>(
        future: _loading,
        builder: (context, snapshot) {
          if (snapshot.hasError) {
            final error = snapshot.error;
            return ErrorBanner(
              message: error is ApiException
                  ? error.message
                  : _reviewing
                  ? 'This receipt could not be loaded.'
                  : 'This transaction could not be loaded.',
            );
          }
          if (snapshot.connectionState != ConnectionState.done ||
              profile == null) {
            return const Center(child: CircularProgressIndicator());
          }
          return _form(profile.baseCurrency, categories, sources);
        },
      ),
    );
  }

  Widget _form(
    String currency,
    List<Category> categories,
    List<IncomeSource> sources,
  ) {
    final categoryChoices = _categoryChoices(categories);
    final sourceChoices = sources
        .where((s) => s.isActive || s.id == _sourceId)
        .toList();

    return Form(
      key: _formKey,
      autovalidateMode: AutovalidateMode.onUserInteractionIfError,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (_reviewing) ...[
            ReceiptImagePreview(image: _receiptImage),
            const SizedBox(height: 12),
            ReceiptWarnings(codes: _warnings),
            const SizedBox(height: 16),
          ],
          if (_fromDraft) ...[const _DraftNotice(), const SizedBox(height: 16)],
          SegmentedButton<String>(
            segments: const [
              ButtonSegment(
                value: 'expense',
                label: Text('Expense'),
                icon: Icon(Icons.north_east),
              ),
              ButtonSegment(
                value: 'income',
                label: Text('Income'),
                icon: Icon(Icons.south_west),
              ),
            ],
            selected: {_type},
            onSelectionChanged: _busy
                ? null
                : (selection) => setState(() {
                    _type = selection.first;
                    // A category of the other kind no longer fits.
                    final current = categories
                        .where((c) => c.id == _categoryId)
                        .firstOrNull;
                    if (current != null && current.kind != _type) {
                      _categoryId = null;
                    }
                  }),
          ),
          const SizedBox(height: 16),
          TextFormField(
            controller: _amount,
            enabled: !_busy,
            autofocus: !_editing && !_reviewing && !_fromDraft,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            textInputAction: TextInputAction.next,
            validator: MoneyInput.validate,
            forceErrorText: _fieldErrors['amount'],
            onChanged: (_) => _clearFieldError('amount'),
            decoration: InputDecoration(
              labelText: 'Amount',
              prefixText: MoneyFormat.symbol(currency),
            ),
          ),
          const SizedBox(height: 16),
          InkWell(
            onTap: _busy ? null : _pickDate,
            child: InputDecorator(
              decoration: InputDecoration(
                labelText: 'Date',
                errorText: _fieldErrors['occurred_on'],
                suffixIcon: const Icon(Icons.calendar_today_outlined),
              ),
              child: Text(Dates.short(_date)),
            ),
          ),
          const SizedBox(height: 16),
          DropdownButtonFormField<String?>(
            key: ValueKey('category-$_type'),
            initialValue: categoryChoices.containsKey(_categoryId)
                ? _categoryId
                : null,
            isExpanded: true,
            decoration: InputDecoration(
              labelText: _type == 'expense'
                  ? 'Category'
                  : 'Category (optional)',
              errorText: _fieldErrors['category_id'],
            ),
            validator: (value) => _type == 'expense' && value == null
                ? 'Choose a category for an expense.'
                : null,
            items: [
              if (_type == 'income')
                const DropdownMenuItem<String?>(child: Text('No category')),
              for (final MapEntry(:key, :value) in categoryChoices.entries)
                DropdownMenuItem<String?>(
                  value: key,
                  child: Text(value, overflow: TextOverflow.ellipsis),
                ),
            ],
            onChanged: _busy ? null : (id) => setState(() => _categoryId = id),
          ),
          if (_type == 'income') ...[
            const SizedBox(height: 16),
            DropdownButtonFormField<String?>(
              initialValue: sourceChoices.any((s) => s.id == _sourceId)
                  ? _sourceId
                  : null,
              isExpanded: true,
              decoration: InputDecoration(
                labelText: 'Income source (optional)',
                errorText: _fieldErrors['income_source_id'],
              ),
              items: [
                const DropdownMenuItem<String?>(child: Text('None')),
                for (final s in sourceChoices)
                  DropdownMenuItem<String?>(value: s.id, child: Text(s.name)),
              ],
              onChanged: _busy ? null : (id) => setState(() => _sourceId = id),
            ),
          ],
          const SizedBox(height: 16),
          TextFormField(
            controller: _merchant,
            enabled: !_busy,
            textCapitalization: TextCapitalization.words,
            textInputAction: TextInputAction.next,
            forceErrorText: _fieldErrors['merchant'],
            onChanged: (_) => _clearFieldError('merchant'),
            validator: (value) => (value ?? '').trim().length > 120
                ? 'Use at most 120 characters.'
                : null,
            decoration: InputDecoration(
              labelText: _type == 'expense'
                  ? 'Merchant (optional)'
                  : 'From (optional)',
            ),
          ),
          const SizedBox(height: 16),
          DropdownButtonFormField<String?>(
            initialValue: _paymentMethod,
            isExpanded: true,
            decoration: const InputDecoration(
              labelText: 'Payment method (optional)',
            ),
            items: [
              const DropdownMenuItem<String?>(child: Text('Not set')),
              for (final MapEntry(:key, :value) in paymentMethodLabels.entries)
                DropdownMenuItem<String?>(value: key, child: Text(value)),
            ],
            onChanged: _busy
                ? null
                : (value) => setState(() => _paymentMethod = value),
          ),
          const SizedBox(height: 16),
          TextFormField(
            controller: _note,
            enabled: !_busy,
            minLines: 2,
            maxLines: 4,
            maxLength: 500,
            textCapitalization: TextCapitalization.sentences,
            forceErrorText: _fieldErrors['note'],
            onChanged: (_) => _clearFieldError('note'),
            decoration: const InputDecoration(
              labelText: 'Note (optional)',
              alignLabelWithHint: true,
            ),
          ),
          if (_error != null) ...[
            const SizedBox(height: 8),
            ErrorBanner(message: _error!),
          ],
          const SizedBox(height: 16),
          SubmitButton(
            label: 'Save',
            busy: _busy,
            onPressed: () => _save(currency),
          ),
        ],
      ),
    );
  }

  /// Live categories of the chosen kind, each sub-category after its parent
  /// as "Parent › Child". The current category stays listed even if archived.
  Map<String, String> _categoryChoices(List<Category> categories) {
    bool usable(Category c) =>
        c.kind == _type && (!c.isArchived || c.id == _categoryId);
    final parents = categories.where((c) => c.parentId == null && usable(c));
    return {
      for (final parent in parents) ...{
        parent.id: parent.name,
        for (final child in categories.where(
          (c) => c.parentId == parent.id && usable(c),
        ))
          child.id: '${parent.name} › ${child.name}',
      },
    };
  }
}

/// Says where the values came from and that nothing is saved yet.
class _DraftNotice extends StatelessWidget {
  const _DraftNotice();

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return DecoratedBox(
      decoration: BoxDecoration(
        color: scheme.secondaryContainer,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(
              Icons.forum_outlined,
              size: 20,
              color: scheme.onSecondaryContainer,
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Text(
                'Drafted by the AI assistant. Check every detail, then tap '
                'Save. Nothing is saved until you do.',
                style: TextStyle(color: scheme.onSecondaryContainer),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
