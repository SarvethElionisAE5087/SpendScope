import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/widgets/empty_state.dart';
import 'package:spendscope_app/core/widgets/error_banner.dart';
import 'package:spendscope_app/features/assistant/data/assistant_api.dart';
import 'package:spendscope_app/features/assistant/presentation/assistant_parts.dart';
import 'package:spendscope_app/features/auth/presentation/widgets/account_menu_button.dart';

/// The AI assistant (T-517): the user's chats and today's questions, or, while
/// it is off, what it does and how to turn it on.
class AssistantScreen extends ConsumerWidget {
  const AssistantScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final consent = ref.watch(aiConsentProvider);
    final enabled = consent.value?.enabled ?? false;
    return Scaffold(
      appBar: AppBar(
        title: const Text('AI assistant'),
        actions: [
          if (enabled)
            IconButton(
              tooltip: 'Privacy and settings',
              icon: const Icon(Icons.privacy_tip_outlined),
              onPressed: () => context.push(AppRoutes.assistantConsent),
            ),
          const AccountMenuButton(),
        ],
      ),
      floatingActionButton: enabled
          ? FloatingActionButton.extended(
              onPressed: () => context.push(AppRoutes.newChat),
              icon: const Icon(Icons.add_comment_outlined),
              label: const Text('New chat'),
            )
          : null,
      body: Align(
        alignment: Alignment.topCenter,
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 720),
          child: switch (consent.value) {
            final AiConsent value when value.enabled => const _Chats(),
            final AiConsent value => _Intro(consent: value),
            null when consent.hasError => _LoadError(
              error: consent.error,
              fallback: 'The assistant could not be loaded.',
              onRetry: () => ref.invalidate(aiConsentProvider),
            ),
            null => const Center(child: CircularProgressIndicator()),
          },
        ),
      ),
    );
  }
}

/// What the assistant does, while it is off.
class _Intro extends StatelessWidget {
  const _Intro({required this.consent});

  final AiConsent consent;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        ExcludeSemantics(
          child: Icon(
            Icons.forum_outlined,
            size: 48,
            color: theme.colorScheme.primary,
          ),
        ),
        const SizedBox(height: 16),
        Semantics(
          header: true,
          child: Text(
            'Ask about your money',
            textAlign: TextAlign.center,
            style: theme.textTheme.headlineSmall,
          ),
        ),
        const SizedBox(height: 8),
        Text(
          consent.outdated
              ? 'The assistant’s terms have changed since you agreed to them. '
                    'Read what changed and turn it on again to keep using it.'
              : 'Ask questions such as “How much did I spend on food last '
                    'month?” or “Am I within my budgets?”. The assistant is '
                    'off until you turn it on.',
          textAlign: TextAlign.center,
        ),
        const SizedBox(height: 24),
        Center(
          child: FilledButton(
            onPressed: () => context.push(AppRoutes.assistantConsent),
            child: Text(
              consent.outdated ? 'Review the changes' : 'Set up the assistant',
            ),
          ),
        ),
      ],
    );
  }
}

/// Today's questions and the chats, most recent first.
class _Chats extends ConsumerWidget {
  const _Chats();

  Future<void> _delete(
    BuildContext context,
    WidgetRef ref,
    Conversation conversation,
  ) async {
    final messenger = ScaffoldMessenger.of(context);
    final confirmed = await confirmDeletion(
      context,
      title: 'Delete this chat?',
      message: 'Its questions and answers are deleted at once.',
      action: 'Delete',
    );
    if (!confirmed) {
      return;
    }
    try {
      await ref.read(assistantApiProvider).delete(conversation.id);
      ref.invalidate(conversationsProvider);
      messenger.showSnackBar(const SnackBar(content: Text('Chat deleted')));
    } on ApiException catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(error.message)));
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final usage = ref.watch(assistantUsageProvider).value;
    final conversations = ref.watch(conversationsProvider);
    return ListView(
      // Room below the last chat for the New chat button.
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 96),
      children: [
        if (usage != null)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 8),
            child: QuotaIndicator(usage: usage),
          ),
        switch (conversations) {
          AsyncData(:final value) when value.isEmpty => const EmptyState(
            icon: Icons.forum_outlined,
            title: 'Ask your first question',
            message:
                'No chats yet. Start one to ask about your spending, budgets '
                'and savings goals.',
          ),
          AsyncData(:final value) => Column(
            children: [
              for (final conversation in value)
                ListTile(
                  contentPadding: const EdgeInsetsDirectional.only(start: 8),
                  leading: const Icon(Icons.chat_bubble_outline),
                  title: Text(
                    conversation.title ?? 'New chat',
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                  ),
                  subtitle: Text(_when(conversation.lastMessageAt)),
                  onTap: () => context.push(AppRoutes.chat(conversation.id)),
                  trailing: IconButton(
                    tooltip: 'Delete chat',
                    icon: const Icon(Icons.delete_outline),
                    onPressed: () => _delete(context, ref, conversation),
                  ),
                ),
            ],
          ),
          AsyncError(:final error) => _LoadError(
            error: error,
            fallback: 'Your chats could not be loaded.',
            onRetry: () => ref.invalidate(conversationsProvider),
          ),
          _ => const Padding(
            padding: EdgeInsets.all(32),
            child: Center(child: CircularProgressIndicator()),
          ),
        },
      ],
    );
  }

  static String _when(DateTime moment) =>
      Dates.dayHeading(DateTime(moment.year, moment.month, moment.day));
}

class _LoadError extends StatelessWidget {
  const _LoadError({
    required this.error,
    required this.fallback,
    required this.onRetry,
  });

  final Object? error;
  final String fallback;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final error = this.error;
    return Padding(
      padding: const EdgeInsets.all(16),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          ErrorBanner(
            message: error is ApiException ? error.message : fallback,
          ),
          const SizedBox(height: 8),
          TextButton(onPressed: onRetry, child: const Text('Try again')),
        ],
      ),
    );
  }
}
