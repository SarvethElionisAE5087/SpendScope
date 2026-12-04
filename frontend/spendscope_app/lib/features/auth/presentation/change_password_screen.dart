import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/widgets/error_banner.dart';
import 'package:spendscope_app/core/widgets/form_page.dart';
import 'package:spendscope_app/core/widgets/submit_button.dart';
import 'package:spendscope_app/features/auth/data/auth_api.dart';
import 'package:spendscope_app/features/auth/presentation/auth_validators.dart';
import 'package:spendscope_app/features/auth/presentation/widgets/password_field.dart';

/// Change the password while signed in (T-110). Other devices are signed out;
/// this one stays signed in.
class ChangePasswordScreen extends ConsumerStatefulWidget {
  const ChangePasswordScreen({super.key});

  static const String successMessage =
      'Password changed. Your other devices have been signed out.';

  @override
  ConsumerState<ChangePasswordScreen> createState() =>
      _ChangePasswordScreenState();
}

class _ChangePasswordScreenState extends ConsumerState<ChangePasswordScreen> {
  final _formKey = GlobalKey<FormState>();
  final _current = TextEditingController();
  final _new = TextEditingController();
  final _confirm = TextEditingController();
  bool _submitting = false;
  String? _error;
  Map<String, String> _fieldErrors = const {};

  @override
  void dispose() {
    _current.dispose();
    _new.dispose();
    _confirm.dispose();
    super.dispose();
  }

  void _clearFieldError(String field) {
    if (_fieldErrors.containsKey(field)) {
      setState(() => _fieldErrors = Map.of(_fieldErrors)..remove(field));
    }
  }

  void _close() => context.go(AppRoutes.home);

  Future<void> _submit() async {
    if (_submitting || !_formKey.currentState!.validate()) {
      return;
    }
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      await ref
          .read(authApiProvider)
          .changePassword(
            currentPassword: _current.text,
            newPassword: _new.text,
          );
      TextInput.finishAutofillContext();
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text(ChangePasswordScreen.successMessage)),
      );
      _close();
    } on ApiException catch (error) {
      if (mounted) {
        setState(() {
          if (error.fieldErrors.isNotEmpty) {
            _fieldErrors = error.fieldErrors;
          } else {
            _error = error.message;
          }
        });
      }
    } finally {
      if (mounted) {
        setState(() => _submitting = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return FormPage(
      title: 'Change password',
      leading: BackButton(onPressed: _close),
      child: AutofillGroup(
        child: Form(
          key: _formKey,
          // After a failed submit, a field's error clears as soon as it is fixed.
          autovalidateMode: AutovalidateMode.onUserInteractionIfError,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const FormHeading(
                heading: 'Choose a new password',
                message:
                    'Your other devices will be signed out. This one stays '
                    'signed in.',
              ),
              const SizedBox(height: 24),
              PasswordField(
                controller: _current,
                label: 'Current password',
                autofillHints: const [AutofillHints.password],
                validator: AuthValidators.existingPassword,
                errorText: _fieldErrors['current_password'],
                onChanged: (_) => _clearFieldError('current_password'),
              ),
              const SizedBox(height: 16),
              PasswordField(
                controller: _new,
                label: 'New password',
                autofillHints: const [AutofillHints.newPassword],
                helperText:
                    'At least ${AuthValidators.minPasswordLength} characters. '
                    'A few unrelated words make a strong password.',
                validator: AuthValidators.newPassword,
                errorText: _fieldErrors['new_password'],
                onChanged: (_) => _clearFieldError('new_password'),
              ),
              const SizedBox(height: 16),
              PasswordField(
                controller: _confirm,
                label: 'Confirm new password',
                autofillHints: const [AutofillHints.newPassword],
                textInputAction: TextInputAction.done,
                validator: (value) =>
                    value == _new.text ? null : "The passwords don't match.",
                onSubmitted: (_) => _submit(),
              ),
              if (_error != null) ...[
                const SizedBox(height: 16),
                ErrorBanner(message: _error!),
              ],
              const SizedBox(height: 24),
              SubmitButton(
                label: 'Change password',
                busy: _submitting,
                onPressed: _submit,
              ),
            ],
          ),
        ),
      ),
    );
  }
}
