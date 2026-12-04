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

/// Email and password sign-in (T-108). On success the router moves on to
/// onboarding or the dashboard.
class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key});

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  final _formKey = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _submitting = false;
  String? _error;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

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
          .read(sessionControllerProvider.notifier)
          .logIn(email: _email.text.trim(), password: _password.text);
      TextInput.finishAutofillContext();
    } on ApiException catch (error) {
      if (mounted) {
        setState(
          () => _error = error.code == 'invalid_credentials'
              ? 'Email or password is incorrect.'
              : error.message,
        );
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
      title: 'Log in',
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
                heading: 'Welcome back',
                message: 'Log in to see your spending, budgets and goals.',
              ),
              const SizedBox(height: 24),
              TextFormField(
                controller: _email,
                keyboardType: TextInputType.emailAddress,
                autocorrect: false,
                autofillHints: const [AutofillHints.email],
                textInputAction: TextInputAction.next,
                validator: AuthValidators.email,
                decoration: const InputDecoration(labelText: 'Email'),
              ),
              const SizedBox(height: 16),
              PasswordField(
                controller: _password,
                label: 'Password',
                autofillHints: const [AutofillHints.password],
                textInputAction: TextInputAction.done,
                validator: AuthValidators.existingPassword,
                onSubmitted: (_) => _submit(),
              ),
              if (_error != null) ...[
                const SizedBox(height: 16),
                ErrorBanner(message: _error!),
              ],
              const SizedBox(height: 24),
              SubmitButton(
                label: 'Log in',
                busy: _submitting,
                onPressed: _submit,
              ),
              const SizedBox(height: 12),
              TextButton(
                onPressed: () => context.go(AppRoutes.register),
                child: const Text('New to SpendScope? Create an account'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
