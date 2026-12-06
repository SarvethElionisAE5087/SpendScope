import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/layout/app_layout.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/widgets/category_avatar.dart';
import 'package:spendscope_app/core/widgets/error_banner.dart';
import 'package:spendscope_app/features/auth/presentation/widgets/account_menu_button.dart';
import 'package:spendscope_app/features/categories/data/categories_api.dart';

enum _Action { edit, archive, unarchive, delete }

/// Category management (T-208): add, rename, recolour, archive and delete.
/// Sub-categories are listed under their parent (one level, decision D-25).
class CategoriesScreen extends ConsumerStatefulWidget {
  const CategoriesScreen({super.key});

  @override
  ConsumerState<CategoriesScreen> createState() => _CategoriesScreenState();
}

class _CategoriesScreenState extends ConsumerState<CategoriesScreen> {
  String _kind = 'expense';
  bool _showArchived = false;

  CategoriesApi get _api => ref.read(categoriesApiProvider);

  Future<void> _run(Future<void> Function() action, String done) async {
    final messenger = ScaffoldMessenger.of(context);
    try {
      await action();
      ref.invalidate(categoriesProvider);
      messenger.showSnackBar(SnackBar(content: Text(done)));
    } on ApiException catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(error.message)));
    }
  }

  Future<void> _delete(Category category) async {
    final messenger = ScaffoldMessenger.of(context);
    try {
      await _api.delete(category.id);
      ref.invalidate(categoriesProvider);
      messenger.showSnackBar(
        SnackBar(content: Text('${category.name} deleted')),
      );
    } on ApiException catch (error) {
      // In use (D-24): the user decides whether to archive instead.
      messenger.showSnackBar(
        SnackBar(
          content: Text(error.message),
          action: error.code == 'category_in_use'
              ? SnackBarAction(
                  label: 'Archive',
                  onPressed: () => _run(
                    () => _api.update(category.id, {'is_archived': true}),
                    '${category.name} archived',
                  ),
                )
              : null,
        ),
      );
    }
  }

  Future<void> _openForm({Category? category}) async {
    final categories = ref.read(categoriesProvider).value ?? const [];
    final saved = await showDialog<bool>(
      context: context,
      builder: (context) => _CategoryDialog(
        kind: category?.kind ?? _kind,
        category: category,
        parents: [
          for (final c in categories)
            if (c.kind == (category?.kind ?? _kind) &&
                c.parentId == null &&
                !c.isArchived &&
                c.id != category?.id)
              c,
        ],
      ),
    );
    if (saved ?? false) {
      ref.invalidate(categoriesProvider);
    }
  }

  void _onAction(Category category, _Action action) => switch (action) {
    _Action.edit => _openForm(category: category),
    _Action.archive => _run(
      () => _api.update(category.id, {'is_archived': true}),
      '${category.name} archived',
    ),
    _Action.unarchive => _run(
      () => _api.update(category.id, {'is_archived': false}),
      '${category.name} restored',
    ),
    _Action.delete => _delete(category),
  };

  @override
  Widget build(BuildContext context) {
    final wide = MediaQuery.sizeOf(context).width >= AppLayout.compactMaxWidth;
    final categories = ref.watch(categoriesProvider);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Categories'),
        actions: [
          if (wide)
            Padding(
              padding: const EdgeInsets.only(right: 8),
              child: FilledButton.icon(
                onPressed: _openForm,
                icon: const Icon(Icons.add),
                label: const Text('Add category'),
              ),
            ),
          const AccountMenuButton(),
        ],
      ),
      floatingActionButton: wide
          ? null
          : FloatingActionButton(
              tooltip: 'Add category',
              onPressed: _openForm,
              child: const Icon(Icons.add),
            ),
      body: Align(
        alignment: Alignment.topCenter,
        child: ConstrainedBox(
          constraints: const BoxConstraints(
            maxWidth: AppLayout.singleColumnMaxWidth + 160,
          ),
          child: ListView(
            padding: const EdgeInsets.only(bottom: 88),
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
                child: SegmentedButton<String>(
                  segments: const [
                    ButtonSegment(value: 'expense', label: Text('Expenses')),
                    ButtonSegment(value: 'income', label: Text('Income')),
                  ],
                  selected: {_kind},
                  showSelectedIcon: false,
                  onSelectionChanged: (s) => setState(() => _kind = s.first),
                ),
              ),
              SwitchListTile(
                title: const Text('Show archived'),
                value: _showArchived,
                onChanged: (value) => setState(() => _showArchived = value),
              ),
              ...switch (categories) {
                AsyncData(:final value) => _tiles(value),
                AsyncError(:final error) => [
                  Padding(
                    padding: const EdgeInsets.all(16),
                    child: ErrorBanner(
                      message: error is ApiException
                          ? error.message
                          : 'Categories could not be loaded.',
                    ),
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

  List<Widget> _tiles(List<Category> all) {
    bool visible(Category c) =>
        c.kind == _kind && (_showArchived || !c.isArchived);
    final parents = all.where((c) => c.parentId == null && visible(c));
    return [
      for (final parent in parents) ...[
        _tile(parent, indent: false),
        for (final child in all.where(
          (c) => c.parentId == parent.id && visible(c),
        ))
          _tile(child, indent: true),
      ],
    ];
  }

  Widget _tile(Category category, {required bool indent}) {
    return ListTile(
      contentPadding: EdgeInsetsDirectional.only(
        start: indent ? 56 : 16,
        end: 4,
      ),
      leading: CategoryAvatar(icon: category.icon, color: category.color),
      title: Text(category.name),
      subtitle: category.isArchived ? const Text('Archived') : null,
      onTap: () => _openForm(category: category),
      trailing: PopupMenuButton<_Action>(
        tooltip: 'Actions for ${category.name}',
        onSelected: (action) => _onAction(category, action),
        itemBuilder: (context) => [
          const PopupMenuItem(value: _Action.edit, child: Text('Edit')),
          if (category.isArchived)
            const PopupMenuItem(
              value: _Action.unarchive,
              child: Text('Restore'),
            )
          else
            const PopupMenuItem(value: _Action.archive, child: Text('Archive')),
          const PopupMenuItem(value: _Action.delete, child: Text('Delete')),
        ],
      ),
    );
  }
}

/// Add or edit a category: name, parent (new categories only), colour, icon.
class _CategoryDialog extends ConsumerStatefulWidget {
  const _CategoryDialog({
    required this.kind,
    required this.parents,
    this.category,
  });

  final String kind;
  final List<Category> parents;
  final Category? category;

  @override
  ConsumerState<_CategoryDialog> createState() => _CategoryDialogState();
}

class _CategoryDialogState extends ConsumerState<_CategoryDialog> {
  final _formKey = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.category?.name);
  late String? _color = widget.category?.color;
  late String? _icon = widget.category?.icon;
  String? _parentId;
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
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
    final api = ref.read(categoriesApiProvider);
    final existing = widget.category;
    try {
      if (existing == null) {
        await api.create({
          'name': _name.text.trim(),
          'kind': widget.kind,
          'parent_id': ?_parentId,
          'color': ?_color,
          'icon': ?_icon,
        });
      } else {
        await api.update(existing.id, {
          'name': _name.text.trim(),
          'color': _color,
          'icon': _icon,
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
    final editing = widget.category != null;
    final kindLabel = widget.kind == 'income' ? 'income' : 'expense';
    return AlertDialog(
      // Scrolls when large text makes it taller than the screen (T-408).
      scrollable: true,
      title: Text(editing ? 'Edit category' : 'New $kindLabel category'),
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
                      return 'Enter a name.';
                    }
                    return name.length > 60
                        ? 'Use at most 60 characters.'
                        : null;
                  },
                  decoration: const InputDecoration(labelText: 'Name'),
                ),
                if (!editing && widget.parents.isNotEmpty) ...[
                  const SizedBox(height: 16),
                  DropdownButtonFormField<String?>(
                    initialValue: _parentId,
                    isExpanded: true,
                    decoration: const InputDecoration(
                      labelText: 'Inside (optional)',
                    ),
                    items: [
                      const DropdownMenuItem<String?>(
                        child: Text('None: a main category'),
                      ),
                      for (final p in widget.parents)
                        DropdownMenuItem<String?>(
                          value: p.id,
                          child: Text(p.name),
                        ),
                    ],
                    onChanged: (id) => setState(() => _parentId = id),
                  ),
                ],
                const SizedBox(height: 16),
                Text('Colour', style: Theme.of(context).textTheme.labelLarge),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 4,
                  children: [
                    for (final hex in categoryColorChoices)
                      _Swatch(
                        hex: hex,
                        selected: _color == hex,
                        onTap: () => setState(() => _color = hex),
                      ),
                  ],
                ),
                const SizedBox(height: 16),
                Text('Icon', style: Theme.of(context).textTheme.labelLarge),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 4,
                  children: [
                    for (final MapEntry(:key, :value)
                        in CategoryIcons.byName.entries)
                      IconButton(
                        tooltip: key.replaceAll('_', ' '),
                        isSelected: _icon == key,
                        onPressed: () => setState(() => _icon = key),
                        icon: Icon(value),
                        style: IconButton.styleFrom(
                          backgroundColor: _icon == key
                              ? Theme.of(context).colorScheme.secondaryContainer
                              : null,
                        ),
                      ),
                  ],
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

class _Swatch extends StatelessWidget {
  const _Swatch({
    required this.hex,
    required this.selected,
    required this.onTap,
  });

  final String hex;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      selected: selected,
      label: 'Colour $hex',
      child: InkResponse(
        onTap: onTap,
        radius: 24,
        child: SizedBox.square(
          dimension: 48,
          child: Center(
            child: Container(
              width: 32,
              height: 32,
              decoration: BoxDecoration(
                color: colorFromHex(hex),
                shape: BoxShape.circle,
                border: selected
                    ? Border.all(
                        color: Theme.of(context).colorScheme.onSurface,
                        width: 3,
                      )
                    : null,
              ),
            ),
          ),
        ),
      ),
    );
  }
}
