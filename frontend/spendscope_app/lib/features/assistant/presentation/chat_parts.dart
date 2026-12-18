/// The pieces of a chat with the AI assistant (chat_screen.dart): starter
/// cards, bubbles, the "Looked up" badge, follow-up questions, the typing
/// dots and the question box. Display only; the screen keeps the state.
library;

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/features/assistant/data/assistant_api.dart';
import 'package:spendscope_app/features/assistant/presentation/answer_text.dart';
import 'package:spendscope_app/features/assistant/presentation/assistant_parts.dart';

/// A question to start a new chat with, and its icon.
typedef StarterQuestion = ({IconData icon, String text});

/// Starter questions as cards: two per row when there is room, one per row on
/// a narrow window or phone. One tap asks the question.
class StarterCards extends StatelessWidget {
  const StarterCards({
    super.key,
    required this.questions,
    required this.enabled,
    required this.onAsk,
  });

  /// Two cards per row from this width.
  static const double twoColumnsMinWidth = 480;

  final List<StarterQuestion> questions;
  final bool enabled;
  final ValueChanged<String> onAsk;

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        const spacing = 12.0;
        final twoColumns = constraints.maxWidth >= twoColumnsMinWidth;
        final width = twoColumns
            ? (constraints.maxWidth - spacing) / 2
            : constraints.maxWidth;
        return Wrap(
          spacing: spacing,
          runSpacing: spacing,
          children: [
            for (final question in questions)
              SizedBox(
                width: width,
                child: _StarterCard(
                  question: question,
                  onTap: enabled ? () => onAsk(question.text) : null,
                ),
              ),
          ],
        );
      },
    );
  }
}

class _StarterCard extends StatelessWidget {
  const _StarterCard({required this.question, required this.onTap});

  final StarterQuestion question;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final enabled = onTap != null;
    return Card.outlined(
      margin: EdgeInsets.zero,
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 64),
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: Row(
              children: [
                ExcludeSemantics(
                  child: Icon(
                    question.icon,
                    color: enabled ? scheme.primary : scheme.onSurfaceVariant,
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Text(
                    question.text,
                    style: TextStyle(
                      color: enabled
                          ? scheme.onSurface
                          : scheme.onSurface.withValues(alpha: 0.6),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// The assistant's round badge beside its answers. Decoration only: screen
/// readers hear "The assistant answered" from the bubble instead.
class AssistantBadge extends StatelessWidget {
  const AssistantBadge({super.key});

  static const double size = 32;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return ExcludeSemantics(
      child: SizedBox.square(
        dimension: size,
        child: DecoratedBox(
          decoration: BoxDecoration(
            color: scheme.primary,
            shape: BoxShape.circle,
          ),
          child: Icon(Icons.auto_awesome, size: 18, color: scheme.onPrimary),
        ),
      ),
    );
  }
}

/// A question (on the end side) or an answer (on the start side, beside the
/// assistant's badge). Under an answer: what it looked up, and Copy.
class ChatBubble extends StatelessWidget {
  const ChatBubble({
    super.key,
    required this.text,
    required this.fromUser,
    this.sources = const [],
    this.onCopy,
  });

  final String text;
  final bool fromUser;
  final List<AnswerSource> sources;

  /// Copies the answer; answers only.
  final VoidCallback? onCopy;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    const corner = Radius.circular(18);
    // The corner next to the speaker is the bubble's tail.
    const tail = Radius.circular(4);
    final bubble = DecoratedBox(
      decoration: BoxDecoration(
        color: fromUser ? scheme.primaryContainer : scheme.surfaceContainerHigh,
        borderRadius: BorderRadiusDirectional.only(
          topStart: fromUser ? corner : tail,
          topEnd: fromUser ? tail : corner,
          bottomStart: corner,
          bottomEnd: corner,
        ).resolve(Directionality.of(context)),
      ),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        // A question is shown as typed. An answer can repeat text from the
        // user's records, so it gets bold and bullets only, never links
        // (answer_text.dart); its figures are tabular, so amounts line up.
        child: fromUser
            ? Text(text, style: TextStyle(color: scheme.onPrimaryContainer))
            : Text.rich(
                answerSpan(
                  text,
                  style: TextStyle(
                    color: scheme.onSurface,
                    fontFeatures: const [FontFeature.tabularFigures()],
                  ),
                ),
              ),
      ),
    );
    if (fromUser) {
      return Padding(
        padding: const EdgeInsetsDirectional.only(top: 12, start: 48),
        child: Align(
          alignment: AlignmentDirectional.centerEnd,
          child: Semantics(container: true, label: 'You asked', child: bubble),
        ),
      );
    }
    return Padding(
      padding: const EdgeInsetsDirectional.only(top: 12, end: 32),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const AssistantBadge(),
          const SizedBox(width: 8),
          Flexible(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Semantics(
                  container: true,
                  label: 'The assistant answered',
                  child: bubble,
                ),
                if (sources.isNotEmpty || onCopy != null)
                  Wrap(
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      if (sources.isNotEmpty)
                        Padding(
                          padding: const EdgeInsetsDirectional.only(
                            top: 6,
                            end: 4,
                          ),
                          child: SourcePill(sources: sources),
                        ),
                      if (onCopy != null)
                        IconButton(
                          tooltip: 'Copy answer',
                          icon: const Icon(Icons.copy_outlined, size: 18),
                          color: scheme.onSurfaceVariant,
                          onPressed: onCopy,
                        ),
                    ],
                  ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// What an answer looked up, as a small rounded badge.
class SourcePill extends StatelessWidget {
  const SourcePill({super.key, required this.sources});

  final List<AnswerSource> sources;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    return DecoratedBox(
      decoration: BoxDecoration(
        color: scheme.surfaceContainerHighest,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            ExcludeSemantics(
              child: Icon(
                Icons.manage_search,
                size: 16,
                color: scheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(width: 6),
            Flexible(
              child: Text(
                'Looked up: ${sources.map(describeSource).join('; ')}',
                style: theme.textTheme.bodySmall?.copyWith(
                  color: scheme.onSurfaceVariant,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Copies an answer as the user reads it: plain text, without the asterisks
/// of bold and with bullets as "•". It stays on the device.
Future<void> copyAnswer(BuildContext context, String answer) async {
  final messenger = ScaffoldMessenger.of(context);
  await Clipboard.setData(
    ClipboardData(text: answerSpan(answer).toPlainText()),
  );
  messenger.showSnackBar(const SnackBar(content: Text('Answer copied')));
}

/// Follow-up questions under the latest answer; one tap asks it (T-524).
class FollowUpButtons extends StatelessWidget {
  const FollowUpButtons({
    super.key,
    required this.questions,
    required this.onAsk,
  });

  final List<String> questions;
  final ValueChanged<String> onAsk;

  @override
  Widget build(BuildContext context) {
    if (questions.isEmpty) {
      return const SizedBox.shrink();
    }
    return Padding(
      padding: const EdgeInsetsDirectional.only(
        top: 8,
        start: AssistantBadge.size + 8,
        end: 32,
      ),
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

/// Shown while the assistant works on an answer: three dots that pulse in
/// turn beside its badge. Screen readers hear "Looking at your records…". The
/// dots stand still when the system asks for less motion.
class TypingIndicator extends StatefulWidget {
  const TypingIndicator({super.key});

  static const String label = 'Looking at your records…';

  @override
  State<TypingIndicator> createState() => _TypingIndicatorState();
}

class _TypingIndicatorState extends State<TypingIndicator>
    with SingleTickerProviderStateMixin {
  late final AnimationController _pulse = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 1200),
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.disableAnimationsOf(context)) {
      _pulse
        ..stop()
        ..value = 0;
    } else if (!_pulse.isAnimating) {
      _pulse.repeat();
    }
  }

  @override
  void dispose() {
    _pulse.dispose();
    super.dispose();
  }

  /// How bright dot [index] is at this moment: each one peaks in turn.
  double _brightness(int index) {
    final phase = (_pulse.value - index / 3) % 1.0;
    final wave = phase < 0.5 ? phase * 2 : (1 - phase) * 2;
    return 0.3 + 0.7 * wave;
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Semantics(
        liveRegion: true,
        label: TypingIndicator.label,
        child: ExcludeSemantics(
          child: Row(
            children: [
              const AssistantBadge(),
              const SizedBox(width: 8),
              DecoratedBox(
                decoration: BoxDecoration(
                  color: scheme.surfaceContainerHigh,
                  borderRadius: BorderRadius.circular(18),
                ),
                child: Padding(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 16,
                    vertical: 14,
                  ),
                  child: AnimatedBuilder(
                    animation: _pulse,
                    builder: (context, _) => Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        for (var index = 0; index < 3; index++)
                          Padding(
                            padding: EdgeInsets.only(left: index == 0 ? 0 : 6),
                            child: Opacity(
                              key: ValueKey('typing-dot-$index'),
                              opacity: _brightness(index),
                              child: SizedBox.square(
                                dimension: 8,
                                child: DecoratedBox(
                                  decoration: BoxDecoration(
                                    color: scheme.onSurfaceVariant,
                                    shape: BoxShape.circle,
                                  ),
                                ),
                              ),
                            ),
                          ),
                      ],
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// The question box: a rounded field that grows from one to four lines, with
/// Send inside it. While an answer is on its way, Send turns into a spinner.
class ChatComposer extends StatelessWidget {
  const ChatComposer({
    super.key,
    required this.controller,
    required this.enabled,
    required this.busy,
    required this.maxLength,
    required this.onSend,
    this.usage,
  });

  /// From this many characters, the field shows how many are left.
  static const int counterFrom = 900;

  final TextEditingController controller;
  final bool enabled;
  final bool busy;
  final int maxLength;
  final VoidCallback onSend;
  final AssistantUsage? usage;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    const pill = BorderRadius.all(Radius.circular(28));
    final usage = this.usage;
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
          TextField(
            controller: controller,
            enabled: enabled,
            minLines: 1,
            maxLines: 4,
            maxLength: maxLength,
            // Enter sends, on Windows too; long questions still wrap.
            keyboardType: TextInputType.text,
            textInputAction: TextInputAction.send,
            onSubmitted: (_) => onSend(),
            buildCounter:
                (
                  context, {
                  required currentLength,
                  required isFocused,
                  required maxLength,
                }) => currentLength > counterFrom
                ? Text('$currentLength / $maxLength')
                : null,
            decoration: InputDecoration(
              labelText: 'Your question',
              floatingLabelBehavior: FloatingLabelBehavior.never,
              filled: true,
              fillColor: scheme.surfaceContainerHighest,
              contentPadding: const EdgeInsetsDirectional.fromSTEB(
                20,
                14,
                8,
                14,
              ),
              border: const OutlineInputBorder(
                borderRadius: pill,
                borderSide: BorderSide.none,
              ),
              enabledBorder: const OutlineInputBorder(
                borderRadius: pill,
                borderSide: BorderSide.none,
              ),
              disabledBorder: const OutlineInputBorder(
                borderRadius: pill,
                borderSide: BorderSide.none,
              ),
              focusedBorder: OutlineInputBorder(
                borderRadius: pill,
                borderSide: BorderSide(color: scheme.primary, width: 2),
              ),
              suffixIcon: Padding(
                padding: const EdgeInsetsDirectional.only(end: 4),
                child: AnimatedSwitcher(
                  duration: const Duration(milliseconds: 200),
                  child: busy
                      ? const SizedBox.square(
                          key: ValueKey('sending'),
                          dimension: 48,
                          child: Center(
                            child: SizedBox.square(
                              dimension: 20,
                              child: CircularProgressIndicator(
                                strokeWidth: 2,
                                semanticsLabel: 'Sending',
                              ),
                            ),
                          ),
                        )
                      : IconButton.filled(
                          key: const ValueKey('send'),
                          tooltip: 'Send',
                          onPressed: enabled ? onSend : null,
                          icon: const Icon(Icons.arrow_upward),
                        ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
