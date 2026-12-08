import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/widgets/error_banner.dart';
import 'package:spendscope_app/core/widgets/form_page.dart';
import 'package:spendscope_app/core/widgets/submit_button.dart';
import 'package:spendscope_app/features/account/presentation/save_download.dart';
import 'package:spendscope_app/features/auth/data/auth_api.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';
import 'package:spendscope_app/features/legal/presentation/legal_document_screen.dart';

/// Shown to a signed-in account that has not accepted the current terms and
/// privacy notice, or not confirmed being 18 or older (T-407). The user can
/// accept, or download their data, delete the account or log out instead.
class TermsUpdateScreen extends ConsumerStatefulWidget {
  const TermsUpdateScreen({super.key});

  @override
  ConsumerState<TermsUpdateScreen> createState() => _TermsUpdateScreenState();
}

class _TermsUpdateScreenState extends ConsumerState<TermsUpdateScreen> {
  bool _adult = false;
  bool _accepted = false;
  bool _busy = false;
  String? _error;

  Future<void> _accept() async {
    if (_busy) {
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final user = await ref.read(authApiProvider).acceptTerms();
      // The router moves on as soon as the account is up to date.
      ref.read(sessionControllerProvider.notifier).updateUser(user);
    } on ApiException catch (error) {
      if (mounted) {
        setState(() {
          _busy = false;
          _error = error.message;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final messenger = ScaffoldMessenger.of(context);
    Widget check(String label, bool value, ValueChanged<bool> onChanged) =>
        CheckboxListTile(
          contentPadding: EdgeInsets.zero,
          controlAffinity: ListTileControlAffinity.leading,
          value: value,
          onChanged: (checked) => setState(() => onChanged(checked ?? false)),
          title: Text(label),
        );
    return FormPage(
      title: 'Updated terms',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const FormHeading(
            heading: 'Please review our updated terms',
            message:
                'We have published version $currentTermsVersion of the '
                'SpendScope Terms of Use and Privacy Notice. They explain '
                'what data we keep and why, how to download or delete it, the '
                '30 days you have to change your mind after deleting your '
                'account, and the optional receipt scanning and AI assistant, '
                'which stay off unless you turn them on.',
          ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final document in LegalDocument.values)
                OutlinedButton(
                  onPressed: () => context.push(document.route),
                  child: Text('Read the ${document.title}'),
                ),
            ],
          ),
          const SizedBox(height: 16),
          check('I am 18 or older.', _adult, (value) => _adult = value),
          check(
            'I accept the Terms of Use and Privacy Notice.',
            _accepted,
            (value) => _accepted = value,
          ),
          if (_error != null) ...[
            const SizedBox(height: 8),
            ErrorBanner(message: _error!),
          ],
          const SizedBox(height: 16),
          SubmitButton(
            label: 'Accept and continue',
            busy: _busy,
            onPressed: _adult && _accepted ? _accept : null,
          ),
          const SizedBox(height: 16),
          Wrap(
            alignment: WrapAlignment.center,
            children: [
              TextButton(
                onPressed: () => saveDownload(
                  ref,
                  messenger,
                  (api) => api.allMyData(),
                  'application/json',
                ),
                child: const Text('Download my data'),
              ),
              TextButton(
                onPressed: () => context.go(AppRoutes.deleteAccount),
                child: const Text('Delete my account'),
              ),
              TextButton(
                onPressed: () =>
                    ref.read(sessionControllerProvider.notifier).logOut(),
                child: const Text('Log out'),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
