import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/core/network/api_call.dart';
import 'package:spendscope_app/core/network/auth_interceptor.dart';
import 'package:spendscope_app/features/transactions/data/transactions_api.dart';

/// An uploaded receipt or UPI payment screenshot
/// (docs/API_DOCUMENTATION.md §3.12).
class Receipt {
  const Receipt({
    required this.id,
    required this.kind,
    required this.status,
    this.extracted,
    this.failureReason,
    this.transactionId,
  });

  factory Receipt.fromJson(Map<String, dynamic> json) => Receipt(
    id: json['id'] as String,
    kind: json['kind'] as String,
    status: json['status'] as String,
    extracted: json['extracted'] as Map<String, dynamic>?,
    failureReason: json['failure_reason'] as String?,
    transactionId: json['transaction_id'] as String?,
  );

  final String id;

  /// `receipt` or `upi_screenshot`.
  final String kind;

  /// `pending`, `processing`, `processed`, `failed` or `confirmed`.
  final String status;

  /// What the server read from the image; every value may be missing.
  final Map<String, dynamic>? extracted;

  /// Why reading failed, written for the user.
  final String? failureReason;

  /// The transaction this receipt was saved as, once confirmed.
  final String? transactionId;

  /// Still being read by the server.
  bool get isReading => status == 'pending' || status == 'processing';
  bool get isConfirmed => status == 'confirmed';
  bool get isUpiScreenshot => kind == 'upi_screenshot';
}

/// The answer to an upload: the receipt, and whether this exact file had been
/// uploaded before (then no new receipt was made).
class ReceiptUpload {
  const ReceiptUpload(this.receipt, {required this.duplicate});

  final Receipt receipt;
  final bool duplicate;
}

/// What the review form starts with. Values are only suggestions.
class ReceiptDraft {
  const ReceiptDraft({
    this.amount,
    this.date,
    this.merchant,
    this.paymentMethod,
    this.warnings = const [],
  });

  /// Reads the suggested fields of [receipt] (empty if it was not read).
  factory ReceiptDraft.fromReceipt(Receipt receipt) {
    final fields = receipt.extracted;
    if (fields == null) {
      return const ReceiptDraft();
    }
    final warnings = [
      for (final warning in (fields['warnings'] as List<dynamic>? ?? const []))
        warning as String,
    ];
    final upi = receipt.isUpiScreenshot;
    // A failed or pending payment is shown, never pre-filled as an expense
    // (docs/API_DOCUMENTATION.md §3.15).
    final unpaid =
        warnings.contains('payment_failed') ||
        warnings.contains('payment_pending');
    final date = fields['date'] as String?;
    return ReceiptDraft(
      amount: unpaid ? null : fields[upi ? 'amount' : 'total'] as String?,
      date: date == null ? null : Dates.fromApi(date),
      merchant: fields[upi ? 'payee_name' : 'merchant'] as String?,
      paymentMethod: upi ? 'upi' : null,
      warnings: warnings,
    );
  }

  /// A decimal string, such as `566.00`.
  final String? amount;
  final DateTime? date;
  final String? merchant;
  final String? paymentMethod;

  /// Codes such as `payment_failed` or `duplicate_upi_reference`.
  final List<String> warnings;
}

/// An image ready to send: JPEG or PNG bytes.
class UploadImage {
  const UploadImage({
    required this.bytes,
    required this.fileName,
    required this.contentType,
  });

  final Uint8List bytes;
  final String fileName;

  /// `image/jpeg` or `image/png`.
  final String contentType;
}

/// Calls `/receipts`. Every method throws `ApiException` on failure.
class ReceiptsApi {
  ReceiptsApi(this._dio);

  final Dio _dio;

  /// Sends the image; the server then reads it in the background.
  Future<ReceiptUpload> upload(UploadImage image) async {
    final [type, subtype] = image.contentType.split('/');
    final form = FormData.fromMap({
      'file': MultipartFile.fromBytes(
        image.bytes,
        filename: image.fileName,
        contentType: DioMediaType(type, subtype),
      ),
    });
    final response = await apiCall(
      () => _dio.post<Map<String, dynamic>>('receipts', data: form),
    );
    final body = response.data!;
    return ReceiptUpload(
      Receipt.fromJson(body),
      duplicate: body['duplicate'] as bool? ?? false,
    );
  }

  Future<Receipt> get(String id) async {
    final response = await apiCall(
      () => _dio.get<Map<String, dynamic>>('receipts/$id'),
    );
    return Receipt.fromJson(response.data!);
  }

  /// The stored image (served only to its owner, never cached).
  Future<Uint8List> image(String id) async {
    final response = await apiCall(
      () => _dio.get<List<int>>(
        'receipts/$id/image',
        options: Options(responseType: ResponseType.bytes),
      ),
    );
    return Uint8List.fromList(response.data!);
  }

  /// Reads the image again, for example after reading failed.
  Future<Receipt> reprocess(String id) async {
    final response = await apiCall(
      () => _dio.post<Map<String, dynamic>>('receipts/$id/reprocess'),
    );
    return Receipt.fromJson(response.data!);
  }

  /// Saves the reviewed transaction and links the receipt to it.
  Future<Transaction> confirm(String id, Map<String, Object?> fields) async {
    final response = await apiCall(
      () =>
          _dio.post<Map<String, dynamic>>('receipts/$id/confirm', data: fields),
    );
    return Transaction.fromJson(response.data!);
  }
}

final receiptsApiProvider = Provider<ReceiptsApi>(
  (ref) => ReceiptsApi(ref.watch(authorizedDioProvider)),
);
