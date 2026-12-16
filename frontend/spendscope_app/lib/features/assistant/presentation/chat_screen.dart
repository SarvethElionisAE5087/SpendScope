import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/widgets/error_banner.dart';
import 'package:spendscope_app/features/assistant/data/assistant_api.dart';
import 'package:spendscope_app/features/assistant/presentation/ai_consent_text.dart';
import 'package:spendscope_app/features/assistant/presentation/answer_text.dart';
import 'package:spendscope_app/features/assistant/presentation/assistant_parts.dart';
import 'package:spendscope_app/features/assistant/presentation/draft_card.dart';
import 'package:spendscope_app/features/assistant/presentation/follow_ups.dart';
import 'package:spendscope_app/features/profile/presentation/current_profile.dart';

/// One chat with the AI assistant (T-517): its questions and answers, today's
/// questions left, and a box to ask the next one. Without [conversationId] it
/// is a new chat, created on the server with the first question. Transactions
/// the assistant drafts appear as cards under its answer (T-522).
class ChatScreen extends ConsumerStatefulWidget {
  const ChatScreen({super.key, this.conversationId});

  final String? conversationId;

  /// The longest question the server accepts.
  static const int maxQuestionLength = 1000;

  @override
  ConsumerState<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends ConsumerState<ChatScreen> {
  static const List<String> _suggestions = [
    'How much did I spend last month?',
    'Which category did I spend the most on this month?',
    'Am I within my budgets this month?',
    'How are my savings goals doing?',
  ];

  final TextEditingController _input = TextEditingController();
  late String? _conversationId = widget.conversationId;
  String? _title;
  List<ChatMessage> _messages = const [];
  late bool _loading = widget.conversationId != null;
  String? _loadError;

  /// The question waiting for its answer.
  String? _pending;
  ApiException? _error;

  /// Today's usage from the latest answer; until then, from the server.
  AssistantUsage? _usage;

  AssistantApi get _api => ref.read(assistantApiProvider);

  @override
  void initState() {
    super.initState();
    if (_conversationId != null) {
      _load(_conversationId!);
    }
  }

  @override
  void dispose() {
    _input.dispose();
    super.dispose();
  }

  Future<void> _load(String id) async {
    try {
      final detail = await _api.conversation(id);
      if (mounted) {
        setState(() {
          _messages = detail.messages;
          _title = detail.conversation.title;
          _loading = false;
          _loadError = null;
        });
      }
    } on ApiException catch (error) {
      if (mounted) {
        setState(() {
          _loading = false;
          _loadError = AssistantErrors.message(error);
        });
      }
    }
  }

  void _retryLoad() {
    setState(() {
      _loading = true;
      _loadError = null;
    });
    _load(_conversationId!);
  }

  void _back() =>
      context.canPop() ? context.pop() : context.go(AppRoutes.assistant);

  Future<void> _send([String? text]) async {
    final question = (text ?? _input.text).trim();
    if (question.isEmpty || _pending != null) {
      return;
    }
    // Kept for after the answer: the user may leave this screen meanwhile.
    final container = ProviderScope.containerOf(context, listen: false);
    setState(() {
      _pending = question;
      _error = null;
    });
    _input.clear();
    var id = _conversationId;
    try {
      id ??= (await _api.start()).id;
      _conversationId = id;
      final answer = await _api.ask(id, question);
      if (mounted) {
        setState(() {
          _messages = [..._messages, answer.question, answer.message];
          _usage = answer.usage;
          _title ??= question.split('\n').first;
          _pending = null;
        });
      }
    } on ApiException catch (error) {
      if (mounted) {
        // Saved on the server but not answered: show it from the history.
        // Otherwise nothing was saved, so the question goes back in the box.
        final saved = error.code == AssistantErrors.providerUnavailable;
        if (!saved && _input.text.isEmpty) {
          _input.text = question;
        }
        setState(() {
          _pending = null;
          _error = error;
          _usage = null; // reloaded below
        });
        if (saved && id != null) {
          await _load(id);
        }
      }
    } finally {
      container
        ..invalidate(conversationsProvider)
        ..invalidate(assistantUsageProvider);
    }
  }

  /// Opens the pre-filled transaction form; once saved, the chat is reloaded
  /// so the card shows the saved transaction.
  Future<void> _review(AssistantDraft draft) async {
    final saved = await context.push<bool>(
      AppRoutes.reviewDraft(draft.id),
      extra: draft,
    );
    final id = _conversationId;
    if ((saved ?? false) && mounted && id != null) {
      await _load(id);
    }
  }

  Future<void> _turnOn() async {
    await context.push(AppRoutes.assistantConsent);
    if (mounted) {
      setState(() => _error = null);
    }
  }

  Future<void> _delete() async {
    final id = _conversationId;
    if (id == null) {
      return;
    }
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
      await _api.delete(id);
      ref.invalidate(conversationsProvider);
      messenger.showSnackBar(const SnackBar(content: Text('Chat deleted')));
      if (mounted) {
        _back();
      }
    } on ApiException catch (error) {
      messenger.showSnackBar(SnackBar(content: Text(error.message)));
    }
  }

  @override
  Widget build(BuildContext context) {
    final usage = _usage ?? ref.watch(assistantUsageProvider).value;
    final error = _error;
    // Asking again cannot help until tomorrow, or until it is turned on.
    final blocked =
        (usage != null && usage.left == 0) ||
        error?.code == AssistantErrors.notEnabled ||
        error?.code == AssistantErrors.unavailableToday ||
        error?.code == AssistantErrors.dailyLimit;
    return Scaffold(
      appBar: AppBar(
        leading: BackButton(onPressed: _back),
        title: Text(
          _title ?? 'New chat',
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
        ),
        actions: [
          if (_conversationId != null && _pending == null)
            IconButton(
              tooltip: 'Delete chat',
              icon: const Icon(Icons.delete_outline),
              onPressed: _delete,
            ),
        ],
      ),
      body: SafeArea(
        child: Align(
          alignment: Alignment.topCenter,
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 720),
            child: LayoutBuilder(
              builder: (context, constraints) => Column(
                children: [
                  Expanded(
                    child: _history(
                      blocked,
                      error == null ? null : _errorBlock(error, usage),
                    ),
                  ),
                  // At most half the height, so the chat stays visible with
                  // large text or the keyboard open.
                  ConstrainedBox(
                    constraints: BoxConstraints(
                      maxHeight: constraints.maxHeight / 2,
                    ),
                    child: SingleChildScrollView(
                      child: _composer(usage, blocked),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }

  /// Why the last question failed, as the newest entry of the chat.
  Widget _errorBlock(ApiException error, AssistantUsage? usage) => Padding(
    padding: const EdgeInsets.only(top: 12),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        ErrorBanner(
          message: AssistantErrors.message(
            error,
            dailyLimit: usage?.dailyLimit,
          ),
        ),
        if (error.code == AssistantErrors.notEnabled)
          Align(
            child: TextButton(
              onPressed: _turnOn,
              child: const Text('Turn on the assistant'),
            ),
          ),
      ],
    ),
  );

  Widget _history(bool blocked, Widget? error) {
    if (_loading) {
      return const Center(child: CircularProgressIndicator());
    }
    final loadError = _loadError;
    if (loadError != null) {
      return ListView(
        padding: const EdgeInsets.all(16),
        children: [
          ErrorBanner(message: loadError),
          const SizedBox(height: 8),
          Center(
            child: TextButton(
              onPressed: _retryLoad,
              child: const Text('Try again'),
            ),
          ),
        ],
      );
    }
    final pending = _pending;
    if (_messages.isEmpty && pending == null) {
      return _emptyChat(blocked, error);
    }
    final locale = ref.watch(currentProfileProvider).value?.locale ?? 'en-IN';
    final items = <Widget>[
      for (final message in _messages) ...[
        _Bubble(
          text: message.content,
          fromUser: message.fromUser,
          sources: message.sources,
        ),
        for (final draft in message.drafts)
          DraftCard(
            draft: draft,
            locale: locale,
            onReview: _pending == null ? () => _review(draft) : null,
            onView: draft.transactionId == null
                ? null
                : () => context.go(AppRoutes.transaction(draft.transactionId!)),
          ),
      ],
      if (pending == null &&
          error == null &&
          !blocked &&
          _messages.isNotEmpty &&
          !_messages.last.fromUser)
        _FollowUps(questions: followUpsFor(_messages.last), onAsk: _send),
      if (pending != null) ...[
        _Bubble(text: pending, fromUser: true),
        const _Thinking(),
      ],
      ?error,
    ];
    // Reversed, so the newest message sits just above the question box and
    // the list stays there as answers arrive.
    return SelectionArea(
      child: ListView(
        reverse: true,
        padding: const EdgeInsets.all(16),
        children: items.reversed.toList(),
      ),
    );
  }

  Widget _emptyChat(bool blocked, Widget? error) {
    final theme = Theme.of(context);
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        // At the top, where it is seen first.
        if (error != null) ...[error, const SizedBox(height: 16)],
        Semantics(
          header: true,
          child: Text(
            'Ask about your spending, budgets and savings goals',
            style: theme.textTheme.titleMedium,
          ),
        ),
        const SizedBox(height: 4),
        Text(
          AiConsentText.advice,
          style: theme.textTheme.bodySmall?.copyWith(
            color: theme.colorScheme.onSurfaceVariant,
          ),
        ),
        const SizedBox(height: 8),
        for (final suggestion in _suggestions)
          ListTile(
            contentPadding: EdgeInsets.zero,
            leading: const Icon(Icons.lightbulb_outline),
            title: Text(suggestion),
            enabled: !blocked,
            onTap: () => _send(suggestion),
          ),
      ],
    );
  }

  Widget _composer(AssistantUsage? usage, bool blocked) {
    final canAsk = !blocked && _loadError == null && !_loading;
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        mainAxisSize: MainAxisSize.min,
        children: [
          if (usage != null) ...[
            QuotaIndicator(usage: usage),
            const SizedBox(height: 8),
          ],
          Row(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Expanded(
                child: TextField(
                  controller: _input,
                  enabled: canAsk,
                  minLines: 1,
                  maxLines: 4,
                  maxLength: ChatScreen.maxQuestionLength,
                  // Enter sends, on Windows too; long questions still wrap.
                  keyboardType: TextInputType.text,
                  textInputAction: TextInputAction.send,
                  onSubmitted: (_) => _send(),
                  buildCounter:
                      (
                        context, {
                        required currentLength,
                        required isFocused,
                        required maxLength,
                      }) => currentLength > 900
                      ? Text('$currentLength / $maxLength')
                      : null,
                  decoration: const InputDecoration(
                    labelText: 'Your question',
                    border: OutlineInputBorder(),
                  ),
                ),
              ),
              const SizedBox(width: 8),
              IconButton.filled(
                tooltip: 'Send',
                onPressed: canAsk && _pending == null ? _send : null,
                icon: const Icon(Icons.send),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

/// A question (on the right) or an answer (on the left), with what an answer
/// looked up.
class _Bubble extends StatelessWidget {
  const _Bubble({
    required this.text,
    required this.fromUser,
    this.sources = const [],
  });

  final String text;
  final bool fromUser;
  final List<AnswerSource> sources;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final foreground = fromUser ? scheme.onPrimaryContainer : scheme.onSurface;
    return Padding(
      padding: EdgeInsetsDirectional.only(
        top: 8,
        start: fromUser ? 48 : 0,
        end: fromUser ? 0 : 48,
      ),
      child: Align(
        alignment: fromUser
            ? AlignmentDirectional.centerEnd
            : AlignmentDirectional.centerStart,
        child: Semantics(
          container: true,
          label: fromUser ? 'You asked' : 'The assistant answered',
          child: DecoratedBox(
            decoration: BoxDecoration(
              color: fromUser
                  ? scheme.primaryContainer
                  : scheme.surfaceContainerHigh,
              borderRadius: BorderRadius.circular(16),
            ),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  // A question is shown as typed. An answer can repeat text
                  // from the user's records, so it gets bold and bullets
                  // only, never links (answer_text.dart).
                  if (fromUser)
                    Text(text, style: TextStyle(color: foreground))
                  else
                    Text.rich(
                      answerSpan(text, style: TextStyle(color: foreground)),
                    ),
                  if (sources.isNotEmpty) ...[
                    const SizedBox(height: 6),
                    Text(
                      'Looked up: ${sources.map(describeSource).join('; ')}',
                      style: theme.textTheme.bodySmall?.copyWith(
                        color: scheme.onSurfaceVariant,
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Follow-up questions under the latest answer; one tap asks it (T-524).
class _FollowUps extends StatelessWidget {
  const _FollowUps({required this.questions, required this.onAsk});

  final List<String> questions;
  final ValueChanged<String> onAsk;

  @override
  Widget build(BuildContext context) {
    if (questions.isEmpty) {
      return const SizedBox.shrink();
    }
    return Padding(
      padding: const EdgeInsetsDirectional.only(top: 8, end: 48),
      child: Align(
        alignment: AlignmentDirectional.centerStart,
        // Buttons rather than chips, so a long question wraps on a narrow
        // window or with large text instead of overflowing.
        child: Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final question in questions)
              OutlinedButton(
                onPressed: () => onAsk(question),
                child: Text(question),
              ),
          ],
        ),
      ),
    );
  }
}

/// Shown while the assistant works on an answer.
class _Thinking extends StatelessWidget {
  const _Thinking();

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Semantics(
        liveRegion: true,
        child: const Row(
          children: [
            SizedBox.square(
              dimension: 16,
              child: CircularProgressIndicator(strokeWidth: 2),
            ),
            SizedBox(width: 12),
            Expanded(child: Text('Looking at your records…')),
          ],
        ),
      ),
    );
  }
}
