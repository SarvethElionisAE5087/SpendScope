import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/features/account/data/account_api.dart';
import 'package:spendscope_app/features/account/presentation/save_download.dart';
import 'package:spendscope_app/features/legal/presentation/legal_document_screen.dart';
import 'package:spendscope_app/features/auth/presentation/widgets/account_menu_button.dart';

/// The fifth section: management screens that do not need their own tab, and
/// the user's data rights (T-401, T-402).
class MoreScreen extends ConsumerStatefulWidget {
  const MoreScreen({super.key});

  @override
  ConsumerState<MoreScreen> createState() => _MoreScreenState();
}

class _MoreScreenState extends ConsumerState<MoreScreen> {
  bool _busy = false;

  /// Downloads a file and lets the user choose where to save it.
  Future<void> _save(
    Future<DownloadedFile> Function(AccountApi api) download,
    String mimeType,
  ) async {
    if (_busy) {
      return;
    }
    setState(() => _busy = true);
    await saveDownload(ref, ScaffoldMessenger.of(context), download, mimeType);
    if (mounted) {
      setState(() => _busy = false);
    }
  }

  Future<void> _exportCsv() async {
    final today = Dates.today();
    final range = await showDateRangePicker(
      context: context,
      firstDate: DateTime(2000),
      lastDate: today.add(const Duration(days: 1)),
      initialDateRange: DateTimeRange(
        start: DateTime(today.year, today.month),
        end: today,
      ),
      helpText: 'Transactions to export',
      saveText: 'Export',
    );
    if (range != null) {
      await _save(
        (api) => api.transactionsCsv(range.start, range.end),
        'text/csv',
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    Widget item(IconData icon, String label, VoidCallback? onTap) => ListTile(
      leading: Icon(icon),
      title: Text(label),
      trailing: const Icon(Icons.chevron_right),
      enabled: onTap != null,
      onTap: onTap,
    );
    Widget heading(String text) => Padding(
      padding: const EdgeInsets.fromLTRB(16, 24, 16, 8),
      child: Semantics(
        header: true,
        child: Text(text, style: Theme.of(context).textTheme.titleSmall),
      ),
    );
    return Scaffold(
      appBar: AppBar(
        title: const Text('More'),
        actions: const [AccountMenuButton()],
      ),
      body: ListView(
        children: [
          item(
            Icons.forum_outlined,
            'AI assistant',
            () => context.go(AppRoutes.assistant),
          ),
          item(
            Icons.category_outlined,
            'Categories',
            () => context.go(AppRoutes.categories),
          ),
          item(
            Icons.payments_outlined,
            'Income sources',
            () => context.go(AppRoutes.incomeSources),
          ),
          heading('Your data'),
          if (_busy) const LinearProgressIndicator(),
          item(
            Icons.table_view_outlined,
            'Export transactions (CSV)',
            _busy ? null : _exportCsv,
          ),
          item(
            Icons.download_outlined,
            'Download all my data',
            _busy
                ? null
                : () => _save((api) => api.allMyData(), 'application/json'),
          ),
          item(
            Icons.delete_forever_outlined,
            'Delete account',
            _busy ? null : () => context.go(AppRoutes.deleteAccount),
          ),
          heading('About'),
          for (final document in LegalDocument.values)
            item(
              document == LegalDocument.terms
                  ? Icons.description_outlined
                  : Icons.privacy_tip_outlined,
              document.title,
              () => context.push(document.route),
            ),
        ],
      ),
    );
  }
}
