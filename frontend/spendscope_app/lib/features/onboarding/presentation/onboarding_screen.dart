import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/layout/app_layout.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/widgets/error_banner.dart';
import 'package:spendscope_app/core/widgets/form_page.dart';
import 'package:spendscope_app/core/widgets/submit_button.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';
import 'package:spendscope_app/features/onboarding/presentation/region_options.dart';
import 'package:spendscope_app/features/profile/data/profile_api.dart';

/// Guided set-up after registration (T-109, PRD §5.1).
///
/// Step 1: currency, number format and time zone, pre-filled with the India
/// defaults (D-15) and required. Step 2: optional details about the user, with
/// Skip. Income sources and a first budget join the flow once their features
/// exist (M2, M3). Finishing marks onboarding complete on the backend, and the
/// router then shows the dashboard.
class OnboardingScreen extends ConsumerStatefulWidget {
  const OnboardingScreen({super.key});

  @override
  ConsumerState<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends ConsumerState<OnboardingScreen> {
  static const int _stepCount = 2;

  late Future<Profile> _profile;
  int _step = 0;
  bool _busy = false;
  String? _error;
  Map<String, String> _fieldErrors = const {};

  // Step 1, filled from the profile once it has loaded.
  String? _currency;
  String? _format;
  String? _timeZone;

  // Step 2.
  final _detailsForm = GlobalKey<FormState>();
  final _occupation = TextEditingController();
  final _householdSize = TextEditingController();
  final _goals = TextEditingController();
  String? _employmentType;

  ProfileApi get _api => ref.read(profileApiProvider);

  @override
  void initState() {
    super.initState();
    _profile = _loadProfile();
  }

  @override
  void dispose() {
    _occupation.dispose();
    _householdSize.dispose();
    _goals.dispose();
    super.dispose();
  }

  Future<Profile> _loadProfile() async {
    final profile = await _api.getProfile();
    _currency ??= profile.baseCurrency;
    _format ??= profile.locale;
    _timeZone ??= profile.timeZone;
    _employmentType ??= profile.employmentType;
    if (_occupation.text.isEmpty) {
      _occupation.text = profile.occupation ?? '';
    }
    if (_householdSize.text.isEmpty && profile.householdSize != null) {
      _householdSize.text = '${profile.householdSize}';
    }
    if (_goals.text.isEmpty) {
      _goals.text = profile.financialGoalsNote ?? '';
    }
    return profile;
  }

  /// Runs [action] with the busy state and error display shared by all steps.
  Future<void> _run(Future<void> Function() action) async {
    if (_busy) {
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
      _fieldErrors = const {};
    });
    try {
      await action();
    } on ApiException catch (error) {
      if (mounted) {
        setState(() {
          _fieldErrors = error.fieldErrors;
          _error = error.message;
        });
      }
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  Future<void> _saveRegion() => _run(() async {
    await _api.updateProfile({
      'base_currency': _currency,
      'locale': _format,
      'time_zone': _timeZone,
    });
    if (mounted) {
      setState(() => _step = 1);
    }
  });

  Future<void> _finish({required bool saveDetails}) async {
    // A server error stays on its field until the user edits that field.
    if (saveDetails && !_detailsForm.currentState!.validate()) {
      return;
    }
    await _run(() async {
      if (saveDetails) {
        final changes = _detailsChanges();
        if (changes.isNotEmpty) {
          await _api.updateProfile(changes);
        }
      }
      final user = await _api.completeOnboarding();
      ref.read(sessionControllerProvider.notifier).updateUser(user);
    });
  }

  void _clearFieldError(String field) {
    if (_fieldErrors.containsKey(field)) {
      setState(() => _fieldErrors = Map.of(_fieldErrors)..remove(field));
    }
  }

  /// Only the details the user filled in; empty fields are left unset.
  Map<String, Object?> _detailsChanges() {
    final occupation = _occupation.text.trim();
    final householdSize = int.tryParse(_householdSize.text.trim());
    final goals = _goals.text.trim();
    return {
      if (occupation.isNotEmpty) 'occupation': occupation,
      'employment_type': ?_employmentType,
      'household_size': ?householdSize,
      if (goals.isNotEmpty) 'financial_goals_note': goals,
    };
  }

  @override
  Widget build(BuildContext context) {
    return FormPage(
      title: 'Set up SpendScope',
      maxWidth: AppLayout.singleColumnMaxWidth,
      leading: _step > 0
          ? BackButton(
              onPressed: _busy ? null : () => setState(() => _step -= 1),
            )
          : null,
      actions: [
        TextButton(
          onPressed: _busy
              ? null
              : ref.read(sessionControllerProvider.notifier).logOut,
          child: const Text('Log out'),
        ),
      ],
      child: FutureBuilder<Profile>(
        future: _profile,
        builder: (context, snapshot) {
          if (snapshot.hasError) {
            final error = snapshot.error;
            return _LoadFailed(
              message: error is ApiException
                  ? error.message
                  : 'Something went wrong. Please try again.',
              onRetry: () => setState(() {
                _profile = _loadProfile();
              }),
            );
          }
          if (!snapshot.hasData) {
            return const Center(
              child: CircularProgressIndicator(
                semanticsLabel: 'Loading your profile',
              ),
            );
          }
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                'Step ${_step + 1} of $_stepCount',
                style: Theme.of(context).textTheme.labelLarge,
              ),
              const SizedBox(height: 8),
              // Screen readers read the step from the text above; the bar
              // reports its percentage (Flutter requires a number here).
              LinearProgressIndicator(
                value: (_step + 1) / _stepCount,
                semanticsLabel: 'Set-up progress',
              ),
              const SizedBox(height: 24),
              if (_step == 0) _regionStep() else _detailsStep(),
              if (_error != null) ...[
                const SizedBox(height: 16),
                ErrorBanner(message: _error!),
              ],
            ],
          );
        },
      ),
    );
  }

  Widget _regionStep() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        const FormHeading(
          heading: 'Currency and region',
          message:
              'SpendScope uses these to show your amounts and dates. You can '
              'change them later.',
        ),
        const SizedBox(height: 24),
        _Choice(
          label: 'Currency',
          value: _currency,
          options: RegionOptions.currencies,
          errorText: _fieldErrors['base_currency'],
          onChanged: _busy
              ? null
              : (value) => setState(() => _currency = value),
        ),
        const SizedBox(height: 16),
        _Choice(
          label: 'Number format',
          value: _format,
          options: RegionOptions.formats,
          errorText: _fieldErrors['locale'],
          onChanged: _busy ? null : (value) => setState(() => _format = value),
        ),
        const SizedBox(height: 16),
        _Choice(
          label: 'Time zone',
          value: _timeZone,
          options: RegionOptions.timeZones,
          errorText: _fieldErrors['time_zone'],
          onChanged: _busy
              ? null
              : (value) => setState(() => _timeZone = value),
        ),
        const SizedBox(height: 24),
        SubmitButton(label: 'Continue', busy: _busy, onPressed: _saveRegion),
      ],
    );
  }

  Widget _detailsStep() {
    return Form(
      key: _detailsForm,
      // After a failed submit, a field's error clears as soon as it is fixed.
      autovalidateMode: AutovalidateMode.onUserInteractionIfError,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const FormHeading(
            heading: 'About you',
            message:
                'Optional. These details help SpendScope tailor its tips. '
                'Skip this step if you prefer.',
          ),
          const SizedBox(height: 24),
          TextFormField(
            controller: _occupation,
            enabled: !_busy,
            textCapitalization: TextCapitalization.sentences,
            textInputAction: TextInputAction.next,
            forceErrorText: _fieldErrors['occupation'],
            onChanged: (_) => _clearFieldError('occupation'),
            validator: (value) => (value ?? '').trim().length > 100
                ? 'Use at most 100 characters.'
                : null,
            decoration: const InputDecoration(labelText: 'Occupation'),
          ),
          const SizedBox(height: 16),
          DropdownButtonFormField<String?>(
            initialValue: _employmentType,
            decoration: InputDecoration(
              labelText: 'Employment type',
              errorText: _fieldErrors['employment_type'],
            ),
            items: [
              const DropdownMenuItem<String?>(child: Text('Prefer not to say')),
              for (final entry in employmentTypeLabels.entries)
                DropdownMenuItem<String?>(
                  value: entry.key,
                  child: Text(entry.value),
                ),
            ],
            onChanged: _busy
                ? null
                : (value) => setState(() => _employmentType = value),
          ),
          const SizedBox(height: 16),
          TextFormField(
            controller: _householdSize,
            enabled: !_busy,
            keyboardType: TextInputType.number,
            inputFormatters: [FilteringTextInputFormatter.digitsOnly],
            textInputAction: TextInputAction.next,
            forceErrorText: _fieldErrors['household_size'],
            onChanged: (_) => _clearFieldError('household_size'),
            validator: (value) {
              final text = (value ?? '').trim();
              if (text.isEmpty) {
                return null;
              }
              final size = int.tryParse(text);
              return size == null || size < 1 || size > 50
                  ? 'Enter a number from 1 to 50.'
                  : null;
            },
            decoration: const InputDecoration(
              labelText: 'People in your household',
              helperText: 'Including you.',
            ),
          ),
          const SizedBox(height: 16),
          TextFormField(
            controller: _goals,
            enabled: !_busy,
            minLines: 3,
            maxLines: 6,
            maxLength: 1000,
            textCapitalization: TextCapitalization.sentences,
            forceErrorText: _fieldErrors['financial_goals_note'],
            onChanged: (_) => _clearFieldError('financial_goals_note'),
            decoration: const InputDecoration(
              labelText: 'Your money goals',
              hintText: 'For example: build an emergency fund, save for a home',
              alignLabelWithHint: true,
            ),
          ),
          const SizedBox(height: 24),
          SubmitButton(
            label: 'Finish',
            busy: _busy,
            onPressed: () => _finish(saveDetails: true),
          ),
          const SizedBox(height: 8),
          TextButton(
            onPressed: _busy ? null : () => _finish(saveDetails: false),
            child: const Text('Skip for now'),
          ),
        ],
      ),
    );
  }
}

/// A required choice from a fixed list.
class _Choice extends StatelessWidget {
  const _Choice({
    required this.label,
    required this.value,
    required this.options,
    required this.onChanged,
    this.errorText,
  });

  final String label;
  final String? value;
  final Map<String, String> options;
  final ValueChanged<String?>? onChanged;
  final String? errorText;

  @override
  Widget build(BuildContext context) {
    final choices = RegionOptions.withCurrent(options, value);
    return DropdownButtonFormField<String>(
      initialValue: value,
      isExpanded: true,
      decoration: InputDecoration(labelText: label, errorText: errorText),
      items: [
        for (final entry in choices.entries)
          DropdownMenuItem(
            value: entry.key,
            child: Text(entry.value, overflow: TextOverflow.ellipsis),
          ),
      ],
      onChanged: onChanged,
    );
  }
}

class _LoadFailed extends StatelessWidget {
  const _LoadFailed({required this.message, required this.onRetry});

  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        ErrorBanner(message: message),
        const SizedBox(height: 16),
        FilledButton(onPressed: onRetry, child: const Text('Try again')),
      ],
    );
  }
}
