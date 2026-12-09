import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/core/layout/app_layout.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/widgets/error_banner.dart';
import 'package:spendscope_app/features/assistant/data/assistant_api.dart';
import 'package:spendscope_app/features/assistant/presentation/ai_consent_text.dart';
import 'package:spendscope_app/features/assistant/presentation/assistant_parts.dart';
import 'package:spendscope_app/features/legal/presentation/legal_document_screen.dart';

/// What the AI assistant sends and keeps, and the switch that turns it on or
/// off (T-517). Off by default; turning it off deletes every chat at once
/// (D-27).
class AssistantConsentScreen extends ConsumerStatefulWidget {
  const AssistantConsentScreen({super.key});

  @override
  ConsumerState<AssistantConsentScreen> createState() =>
      _AssistantConsentScreenState();
}

class _AssistantConsentScreenState
    extends ConsumerState<AssistantConsentScreen> {
  bool _busy = false;
  String? _error;

  /// The state after this screen's last change, until the reload arrives.
  AiConsent? _latest;

  AssistantApi get _api => ref.read(assistantApiProvider);

  void _back() =>
      context.canPop() ? context.pop() : context.go(AppRoutes.assistant);

  /// Runs [change] and reloads everything that depends on the consent.
  Future<bool> _change(Future<AiConsent> Function() change) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      _latest = await change();
      ref
        ..invalidate(aiConsentProvider)
        ..invalidate(conversationsProvider)
        ..invalidate(assistantUsageProvider);
      return true;
    } on ApiException catch (error) {
      if (mounted) {
        setState(() => _error = error.message);
      }
      return false;
    } finally {
      if (mounted) {
        setState(() => _busy = false);
      }
    }
  }

  Future<void> _turnOn() async {
    final messenger = ScaffoldMessenger.of(context);
    if (await _change(() => _api.turnOn(AiConsentText.version))) {
      messenger.showSnackBar(
        const SnackBar(content: Text('AI assistant turned on')),
      );
      if (mounted) {
        _back();
      }
    }
  }

  Future<void> _turnOff() async {
    final messenger = ScaffoldMessenger.of(context);
    final confirmed = await confirmDeletion(
      context,
      title: 'Turn off the AI assistant?',
      message:
          'All your AI chats will be deleted at once. This cannot be undone. '
          'You can turn the assistant on again later.',
      action: 'Turn off and delete',
    );
    if (confirmed && await _change(_api.turnOff)) {
      messenger.showSnackBar(
        const SnackBar(
          content: Text('AI assistant turned off. Your chats were deleted.'),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final consent = ref.watch(aiConsentProvider);
    final value = _latest ?? consent.value;
    return Scaffold(
      appBar: AppBar(
        leading: BackButton(onPressed: _back),
        title: const Text('AI assistant'),
      ),
      body: Align(
        alignment: Alignment.topCenter,
        child: ConstrainedBox(
          constraints: const BoxConstraints(
            maxWidth: AppLayout.singleColumnMaxWidth,
          ),
          child: ListView(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
            children: [
              if (value == null && consent.hasError) ...[
                ErrorBanner(
                  message: consent.error is ApiException
                      ? (consent.error! as ApiException).message
                      : 'The assistant settings could not be loaded.',
                ),
                const SizedBox(height: 8),
                Center(
                  child: TextButton(
                    onPressed: () => ref.invalidate(aiConsentProvider),
                    child: const Text('Try again'),
                  ),
                ),
              ] else if (value == null)
                const Padding(
                  padding: EdgeInsets.all(32),
                  child: Center(child: CircularProgressIndicator()),
                )
              else
                ..._content(value),
            ],
          ),
        ),
      ),
    );
  }

  List<Widget> _content(AiConsent consent) {
    final theme = Theme.of(context);
    // The server asks for a consent text this app does not have: the user
    // cannot agree to text they were not shown.
    final textMatches = consent.currentVersion == AiConsentText.version;
    final ValueChanged<bool>? onChanged;
    if (_busy) {
      onChanged = null;
    } else if (consent.enabled) {
      onChanged = (_) => _turnOff();
    } else {
      onChanged = textMatches ? (_) => _turnOn() : null;
    }
    final since = consent.consentedAt;
    return [
      if (consent.outdated && textMatches) ...[
        _Notice(
          'The assistant’s terms have changed since you agreed to version '
          '${consent.consentVersion}. Read them below and turn the assistant '
          'on again to keep using it.',
        ),
        const SizedBox(height: 16),
      ],
      Semantics(
        header: true,
        child: Text(
          'Ask about your money',
          style: theme.textTheme.headlineSmall,
        ),
      ),
      const SizedBox(height: 8),
      const Text(AiConsentText.purpose),
      const _Section(
        title: 'Sent to the AI provider',
        icon: Icons.outbox_outlined,
        items: AiConsentText.shared,
      ),
      const _Section(
        title: 'Never sent',
        icon: Icons.block,
        items: AiConsentText.neverShared,
      ),
      const _Section(
        title: 'What is kept',
        icon: Icons.history,
        items: AiConsentText.kept,
      ),
      const SizedBox(height: 12),
      const Text(AiConsentText.advice),
      Align(
        alignment: AlignmentDirectional.centerStart,
        child: TextButton(
          onPressed: () => context.push(LegalDocument.privacy.route),
          child: const Text('Read the Privacy Notice'),
        ),
      ),
      const SizedBox(height: 8),
      Card(
        margin: EdgeInsets.zero,
        child: SwitchListTile(
          value: consent.enabled,
          onChanged: onChanged,
          title: const Text('Use the AI assistant'),
          subtitle: Text(
            consent.enabled
                ? 'On${since == null ? '' : ' since ${Dates.short(since)}'}. '
                      'Turning it off deletes all your chats.'
                : 'I agree to send the data listed above to the AI provider.',
          ),
        ),
      ),
      if (_busy) const LinearProgressIndicator(),
      const SizedBox(height: 8),
      Text(
        'Consent text version ${AiConsentText.version}',
        style: theme.textTheme.bodySmall?.copyWith(
          color: theme.colorScheme.onSurfaceVariant,
        ),
      ),
      if (!textMatches && !consent.enabled) ...[
        const SizedBox(height: 16),
        _Notice(
          'The assistant’s terms have changed (version '
          '${consent.currentVersion}). Update SpendScope to read them and turn '
          'the assistant on.',
        ),
      ],
      if (_error != null) ...[
        const SizedBox(height: 16),
        ErrorBanner(message: _error!),
      ],
    ];
  }
}

/// A titled list, such as what is sent or never sent.
class _Section extends StatelessWidget {
  const _Section({
    required this.title,
    required this.icon,
    required this.items,
  });

  final String title;
  final IconData icon;
  final List<String> items;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.only(top: 20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Semantics(
            header: true,
            child: Text(title, style: theme.textTheme.titleMedium),
          ),
          for (final item in items)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  ExcludeSemantics(
                    child: Icon(
                      icon,
                      size: 20,
                      color: theme.colorScheme.primary,
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(child: Text(item)),
                ],
              ),
            ),
        ],
      ),
    );
  }
}

/// Information the user should notice, such as changed terms.
class _Notice extends StatelessWidget {
  const _Notice(this.message);

  final String message;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Semantics(
      liveRegion: true,
      child: DecoratedBox(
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
                Icons.info_outline,
                size: 20,
                color: scheme.onSecondaryContainer,
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  message,
                  style: TextStyle(color: scheme.onSecondaryContainer),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
