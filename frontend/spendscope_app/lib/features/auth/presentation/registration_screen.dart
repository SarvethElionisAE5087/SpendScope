import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/widgets/error_banner.dart';
import 'package:spendscope_app/core/widgets/form_page.dart';
import 'package:spendscope_app/core/widgets/submit_button.dart';
import 'package:spendscope_app/features/auth/presentation/auth_validators.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';
import 'package:spendscope_app/features/auth/presentation/widgets/password_field.dart';
import 'package:spendscope_app/features/legal/presentation/legal_document_screen.dart';

/// Account creation (T-108). Asks only for a name, email and password, plus
/// consent to the terms (decision D-20, DPDP Act consent record).
class RegistrationScreen extends ConsumerStatefulWidget {
  const RegistrationScreen({super.key});

  @override
  ConsumerState<RegistrationScreen> createState() => _RegistrationScreenState();
}

class _RegistrationScreenState extends ConsumerState<RegistrationScreen> {
  final _formKey = GlobalKey<FormState>();
  final _name = TextEditingController();
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _termsAccepted = false;
  bool _adultConfirmed = false;
  bool _submitting = false;
  String? _error;

  /// Errors the backend reported for single fields, by API field name.
  Map<String, String> _fieldErrors = const {};

  @override
  void dispose() {
    _name.dispose();
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  void _clearFieldError(String field) {
    if (_fieldErrors.containsKey(field)) {
      setState(() => _fieldErrors = Map.of(_fieldErrors)..remove(field));
    }
  }

  Future<void> _submit() async {
    // A server error stays on its field until the user edits that field, so
    // for example a taken email cannot be sent again unchanged.
    if (_submitting || !_formKey.currentState!.validate()) {
      return;
    }
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      await ref
          .read(sessionControllerProvider.notifier)
          .register(
            email: _email.text.trim(),
            password: _password.text,
            displayName: _name.text.trim(),
          );
      TextInput.finishAutofillContext();
    } on ApiException catch (error) {
      if (!mounted) {
        return;
      }
      setState(() {
        if (error.code == 'email_taken') {
          _fieldErrors = {'email': error.message};
        } else if (error.fieldErrors.isNotEmpty) {
          _fieldErrors = error.fieldErrors;
        } else {
          _error = error.message;
        }
      });
    } finally {
      if (mounted) {
        setState(() => _submitting = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return FormPage(
      title: 'Create account',
      leading: BackButton(onPressed: () => context.go(AppRoutes.welcome)),
      child: AutofillGroup(
        child: Form(
          key: _formKey,
          // After a failed submit, a field's error clears as soon as it is fixed.
          autovalidateMode: AutovalidateMode.onUserInteractionIfError,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const FormHeading(
                heading: 'Create your account',
                message:
                    'Just a name, email and password. You can add more '
                    'about yourself later, if you want to.',
              ),
              const SizedBox(height: 24),
              TextFormField(
                controller: _name,
                textCapitalization: TextCapitalization.words,
                autofillHints: const [AutofillHints.name],
                textInputAction: TextInputAction.next,
                validator: AuthValidators.displayName,
                forceErrorText: _fieldErrors['display_name'],
                onChanged: (_) => _clearFieldError('display_name'),
                decoration: const InputDecoration(
                  labelText: 'Name',
                  helperText: 'How SpendScope greets you.',
                ),
              ),
              const SizedBox(height: 16),
              TextFormField(
                controller: _email,
                keyboardType: TextInputType.emailAddress,
                autocorrect: false,
                autofillHints: const [AutofillHints.email],
                textInputAction: TextInputAction.next,
                validator: AuthValidators.email,
                forceErrorText: _fieldErrors['email'],
                onChanged: (_) => _clearFieldError('email'),
                decoration: const InputDecoration(
                  labelText: 'Email',
                  errorMaxLines: 3,
                ),
              ),
              const SizedBox(height: 16),
              PasswordField(
                controller: _password,
                label: 'Password',
                autofillHints: const [AutofillHints.newPassword],
                helperText:
                    'At least ${AuthValidators.minPasswordLength} characters. '
                    'A few unrelated words make a strong password.',
                textInputAction: TextInputAction.done,
                validator: AuthValidators.newPassword,
                errorText: _fieldErrors['password'],
                onChanged: (_) => _clearFieldError('password'),
              ),
              const SizedBox(height: 16),
              _ConsentBox(
                value: _adultConfirmed,
                label: 'I am 18 or older.',
                error: 'You must be 18 or older to use SpendScope.',
                onChanged: (value) => setState(() => _adultConfirmed = value),
              ),
              _ConsentBox(
                value: _termsAccepted,
                label: 'I accept the Terms of Use and Privacy Notice.',
                error: 'Please accept the terms to create an account.',
                onChanged: (value) => setState(() => _termsAccepted = value),
              ),
              Wrap(
                spacing: 8,
                children: [
                  for (final document in LegalDocument.values)
                    TextButton(
                      onPressed: () => context.push(document.route),
                      child: Text('Read the ${document.title}'),
                    ),
                ],
              ),
              if (_error != null) ...[
                const SizedBox(height: 16),
                ErrorBanner(message: _error!),
              ],
              const SizedBox(height: 24),
              SubmitButton(
                label: 'Create account',
                busy: _submitting,
                onPressed: _submit,
              ),
              const SizedBox(height: 12),
              TextButton(
                onPressed: () => context.go(AppRoutes.login),
                child: const Text('Already have an account? Log in'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// A required checkbox that shows [error] under it after a failed submit.
class _ConsentBox extends StatelessWidget {
  const _ConsentBox({
    required this.value,
    required this.label,
    required this.error,
    required this.onChanged,
  });

  final bool value;
  final String label;
  final String error;
  final ValueChanged<bool> onChanged;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return FormField<bool>(
      initialValue: value,
      // Checks the field's own value: it is updated before validation runs.
      validator: (checked) => (checked ?? false) ? null : error,
      builder: (field) => Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          CheckboxListTile(
            value: value,
            onChanged: (checked) {
              onChanged(checked ?? false);
              field.didChange(checked);
            },
            controlAffinity: ListTileControlAffinity.leading,
            contentPadding: EdgeInsets.zero,
            title: Text(label),
          ),
          if (field.hasError)
            Text(
              field.errorText!,
              style: theme.textTheme.bodySmall?.copyWith(
                color: theme.colorScheme.error,
              ),
            ),
        ],
      ),
    );
  }
}
