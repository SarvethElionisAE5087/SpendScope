import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/widgets/error_banner.dart';
import 'package:spendscope_app/core/widgets/form_page.dart';
import 'package:spendscope_app/core/widgets/submit_button.dart';
import 'package:spendscope_app/features/account/data/account_api.dart';
import 'package:spendscope_app/features/auth/presentation/auth_validators.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';
import 'package:spendscope_app/features/auth/presentation/widgets/password_field.dart';

/// Deletes the account after the password (T-402, docs/API_DOCUMENTATION.md
/// §3.4a). Every device is signed out at once; the data is purged after 30
/// days, and signing in before then cancels the deletion.
class DeleteAccountScreen extends ConsumerStatefulWidget {
  const DeleteAccountScreen({super.key});

  @override
  ConsumerState<DeleteAccountScreen> createState() =>
      _DeleteAccountScreenState();
}

class _DeleteAccountScreenState extends ConsumerState<DeleteAccountScreen> {
  final _formKey = GlobalKey<FormState>();
  final _password = TextEditingController();
  bool _understood = false;
  bool _submitting = false;
  String? _passwordError;
  String? _error;

  @override
  void dispose() {
    _password.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (_submitting || !_understood || !_formKey.currentState!.validate()) {
      return;
    }
    final messenger = ScaffoldMessenger.of(context);
    setState(() {
      _submitting = true;
      _error = null;
      _passwordError = null;
    });
    try {
      final purgeAfter = await ref
          .read(accountApiProvider)
          .deleteAccount(_password.text);
      messenger.showSnackBar(
        SnackBar(
          duration: const Duration(seconds: 10),
          content: Text(
            'Your account will be deleted on ${Dates.short(purgeAfter)}. '
            'Sign in before then to cancel.',
          ),
        ),
      );
      // The backend has already ended every session; forget this one too.
      await ref.read(sessionControllerProvider.notifier).forgetSession();
    } on ApiException catch (error) {
      if (mounted) {
        setState(() {
          _submitting = false;
          _passwordError = error.fieldErrors['password'];
          _error = _passwordError == null ? error.message : null;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return FormPage(
      title: 'Delete account',
      leading: BackButton(onPressed: () => context.go(AppRoutes.more)),
      child: Form(
        key: _formKey,
        autovalidateMode: AutovalidateMode.onUserInteractionIfError,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const FormHeading(
              heading: 'Delete your account?',
              message:
                  'You will be signed out on every device now. Your '
                  'transactions, budgets, goals and settings are deleted '
                  'for good after 30 days. Sign in again before then to '
                  'cancel. You can download your data first from More.',
            ),
            const SizedBox(height: 16),
            CheckboxListTile(
              contentPadding: EdgeInsets.zero,
              controlAffinity: ListTileControlAffinity.leading,
              value: _understood,
              onChanged: (value) =>
                  setState(() => _understood = value ?? false),
              title: const Text(
                'I understand that my data will be deleted after 30 days.',
              ),
            ),
            const SizedBox(height: 8),
            PasswordField(
              controller: _password,
              label: 'Password',
              autofillHints: const [AutofillHints.password],
              textInputAction: TextInputAction.done,
              validator: AuthValidators.existingPassword,
              errorText: _passwordError,
              onChanged: (_) {
                if (_passwordError != null) {
                  setState(() => _passwordError = null);
                }
              },
              onSubmitted: (_) => _submit(),
            ),
            if (_error != null) ...[
              const SizedBox(height: 16),
              ErrorBanner(message: _error!),
            ],
            const SizedBox(height: 24),
            Theme(
              data: Theme.of(context).copyWith(
                colorScheme: scheme.copyWith(
                  primary: scheme.error,
                  onPrimary: scheme.onError,
                ),
              ),
              child: SubmitButton(
                label: 'Delete my account',
                busy: _submitting,
                onPressed: _understood ? _submit : null,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
