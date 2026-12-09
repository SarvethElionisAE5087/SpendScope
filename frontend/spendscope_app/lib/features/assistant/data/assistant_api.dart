import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/core/network/api_call.dart';
import 'package:spendscope_app/core/network/auth_interceptor.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';
import 'package:spendscope_app/features/transactions/data/transactions_api.dart';

/// Whether the user has turned the AI assistant on, and for which version of
/// its consent text (docs/API_DOCUMENTATION.md, "AI assistant").
class AiConsent {
  const AiConsent({
    required this.enabled,
    required this.currentVersion,
    this.consentVersion,
    this.consentedAt,
  });

  factory AiConsent.fromJson(Map<String, dynamic> json) => AiConsent(
    enabled: json['enabled'] as bool,
    consentVersion: json['consent_version'] as String?,
    consentedAt: json['consented_at'] == null
        ? null
        : DateTime.parse(json['consented_at'] as String).toLocal(),
    currentVersion: json['current_version'] as String,
  );

  /// False also when the user agreed to an older consent text.
  final bool enabled;

  /// The version the user agreed to, if any.
  final String? consentVersion;
  final DateTime? consentedAt;

  /// The version the server asks for now.
  final String currentVersion;

  /// The user agreed once, but the consent text has changed since.
  bool get outdated =>
      !enabled && consentVersion != null && consentVersion != currentVersion;
}

/// Questions asked today, in the user's time zone, out of [dailyLimit].
class AssistantUsage {
  const AssistantUsage({
    required this.questionsToday,
    required this.dailyLimit,
  });

  factory AssistantUsage.fromJson(Map<String, dynamic> json) => AssistantUsage(
    questionsToday: json['questions_today'] as int,
    dailyLimit: json['daily_limit'] as int,
  );

  final int questionsToday;
  final int dailyLimit;

  int get left =>
      questionsToday >= dailyLimit ? 0 : dailyLimit - questionsToday;
}

/// A chat with the assistant, without its messages.
class Conversation {
  const Conversation({
    required this.id,
    required this.lastMessageAt,
    this.title,
  });

  factory Conversation.fromJson(Map<String, dynamic> json) => Conversation(
    id: json['id'] as String,
    title: json['title'] as String?,
    lastMessageAt: DateTime.parse(json['last_message_at'] as String).toLocal(),
  );

  final String id;

  /// The start of the first question; null until one is asked.
  final String? title;
  final DateTime lastMessageAt;
}

/// A question (`user`) or an answer (`assistant`). An answer carries what it
/// looked up and any transactions it drafted.
class ChatMessage {
  const ChatMessage({
    required this.id,
    required this.role,
    required this.content,
    required this.createdAt,
    this.sources = const [],
    this.drafts = const [],
  });

  factory ChatMessage.fromJson(Map<String, dynamic> json) => ChatMessage(
    id: json['id'] as String,
    role: json['role'] as String,
    content: json['content'] as String,
    createdAt: DateTime.parse(json['created_at'] as String).toLocal(),
    sources: [
      for (final item in json['sources'] as List<dynamic>? ?? const [])
        AnswerSource.fromJson(item as Map<String, dynamic>),
    ],
    drafts: [
      for (final item in json['drafts'] as List<dynamic>? ?? const [])
        AssistantDraft.fromJson(item as Map<String, dynamic>),
    ],
  );

  final String id;
  final String role;
  final String content;
  final DateTime createdAt;
  final List<AnswerSource> sources;
  final List<AssistantDraft> drafts;

  bool get fromUser => role == 'user';
}

/// A transaction the assistant drafted (T-522). Nothing is saved until the
/// user checks it in the transaction form and taps Save.
class AssistantDraft {
  const AssistantDraft({
    required this.id,
    required this.type,
    required this.amount,
    required this.currency,
    required this.occurredOn,
    required this.status,
    this.categoryId,
    this.categoryName,
    this.merchant,
    this.transactionId,
  });

  factory AssistantDraft.fromJson(Map<String, dynamic> json) {
    final category = json['category'] as Map<String, dynamic>?;
    return AssistantDraft(
      id: json['id'] as String,
      type: json['type'] as String,
      amount: json['amount'] as String,
      currency: json['currency'] as String,
      occurredOn: Dates.fromApi(json['occurred_on'] as String),
      categoryId: category?['id'] as String?,
      categoryName: category?['name'] as String?,
      merchant: json['merchant'] as String?,
      status: json['status'] as String,
      transactionId: json['transaction_id'] as String?,
    );
  }

  final String id;

  /// `expense` or `income`.
  final String type;

  /// A decimal string in [currency], such as "450.00".
  final String amount;
  final String currency;
  final DateTime occurredOn;
  final String? categoryId;
  final String? categoryName;
  final String? merchant;

  /// `proposed` until saved, then `confirmed`.
  final String status;

  /// The saved transaction, unless it has been deleted since.
  final String? transactionId;

  bool get saved => status == 'confirmed';
}

/// A conversation with its questions and answers, oldest first.
class ConversationDetail {
  const ConversationDetail({
    required this.conversation,
    required this.messages,
  });

  factory ConversationDetail.fromJson(Map<String, dynamic> json) =>
      ConversationDetail(
        conversation: Conversation.fromJson(json),
        messages: [
          for (final item in json['messages'] as List<dynamic>)
            ChatMessage.fromJson(item as Map<String, dynamic>),
        ],
      );

  final Conversation conversation;
  final List<ChatMessage> messages;
}

/// A look-up an answer is based on: the tool and the period or month it
/// looked at, for example `get_spending_summary` with a start and end date.
class AnswerSource {
  const AnswerSource({required this.tool, required this.arguments});

  factory AnswerSource.fromJson(Map<String, dynamic> json) => AnswerSource(
    tool: json['tool'] as String,
    arguments: json['arguments'] as Map<String, dynamic>,
  );

  final String tool;
  final Map<String, dynamic> arguments;
}

/// The saved question, the answer (with its sources and drafts) and today's
/// usage.
class Answer {
  const Answer({
    required this.question,
    required this.message,
    required this.usage,
  });

  factory Answer.fromJson(Map<String, dynamic> json) => Answer(
    question: ChatMessage.fromJson(json['question'] as Map<String, dynamic>),
    message: ChatMessage.fromJson(json['message'] as Map<String, dynamic>),
    usage: AssistantUsage.fromJson(json['usage'] as Map<String, dynamic>),
  );

  final ChatMessage question;
  final ChatMessage message;
  final AssistantUsage usage;
}

/// Calls `/assistant`. Every method throws `ApiException` on failure.
class AssistantApi {
  AssistantApi(this._dio);

  final Dio _dio;

  /// An answer can take several model and tool calls, so it may take longer
  /// than the client's usual 20 seconds.
  static const Duration answerTimeout = Duration(seconds: 90);

  Future<AiConsent> consent() async {
    final response = await apiCall(
      () => _dio.get<Map<String, dynamic>>('assistant/consent'),
    );
    return AiConsent.fromJson(response.data!);
  }

  /// Turns the assistant on with the consent text [version] the user read.
  Future<AiConsent> turnOn(String version) =>
      _setConsent({'enabled': true, 'consent_version': version});

  /// Turns the assistant off; the server deletes every conversation at once.
  Future<AiConsent> turnOff() => _setConsent({'enabled': false});

  Future<AiConsent> _setConsent(Map<String, Object> body) async {
    final response = await apiCall(
      () => _dio.post<Map<String, dynamic>>('assistant/consent', data: body),
    );
    return AiConsent.fromJson(response.data!);
  }

  Future<AssistantUsage> usage() async {
    final response = await apiCall(
      () => _dio.get<Map<String, dynamic>>('assistant/usage'),
    );
    return AssistantUsage.fromJson(response.data!);
  }

  /// Most recent first.
  Future<List<Conversation>> conversations() async {
    final response = await apiCall(
      () => _dio.get<Map<String, dynamic>>('assistant/conversations'),
    );
    return [
      for (final item in response.data!['items'] as List<dynamic>)
        Conversation.fromJson(item as Map<String, dynamic>),
    ];
  }

  Future<Conversation> start() async {
    final response = await apiCall(
      () => _dio.post<Map<String, dynamic>>('assistant/conversations'),
    );
    return Conversation.fromJson(response.data!);
  }

  Future<ConversationDetail> conversation(String id) async {
    final response = await apiCall(
      () => _dio.get<Map<String, dynamic>>('assistant/conversations/$id'),
    );
    return ConversationDetail.fromJson(response.data!);
  }

  Future<void> delete(String id) =>
      apiCall(() => _dio.delete<void>('assistant/conversations/$id'));

  Future<Answer> ask(String conversationId, String question) async {
    final response = await apiCall(
      () => _dio.post<Map<String, dynamic>>(
        'assistant/conversations/$conversationId/messages',
        data: {'content': question},
        options: Options(receiveTimeout: answerTimeout),
      ),
    );
    return Answer.fromJson(response.data!);
  }

  /// Saves a draft as a transaction from the fields the user reviewed (the
  /// same fields as a new transaction). `409 draft_already_confirmed` the
  /// second time.
  Future<Transaction> confirmDraft(
    String draftId,
    Map<String, Object?> fields,
  ) async {
    final response = await apiCall(
      () => _dio.post<Map<String, dynamic>>(
        'assistant/messages/$draftId/confirm',
        data: fields,
      ),
    );
    return Transaction.fromJson(response.data!);
  }
}

final assistantApiProvider = Provider<AssistantApi>(
  (ref) => AssistantApi(ref.watch(authorizedDioProvider)),
);

/// The signed-in user's AI consent. Invalidate after turning it on or off.
final aiConsentProvider = FutureProvider.autoDispose<AiConsent>((ref) {
  ref.watch(signedInUserIdProvider); // reload for a different user
  return ref.watch(assistantApiProvider).consent();
});

/// Today's questions. Invalidate after asking one.
final assistantUsageProvider = FutureProvider.autoDispose<AssistantUsage>((
  ref,
) {
  ref.watch(signedInUserIdProvider);
  return ref.watch(assistantApiProvider).usage();
});

/// The user's conversations, most recent first. Invalidate after a change.
final conversationsProvider = FutureProvider.autoDispose<List<Conversation>>((
  ref,
) {
  ref.watch(signedInUserIdProvider);
  return ref.watch(assistantApiProvider).conversations();
});
