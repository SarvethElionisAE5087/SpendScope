import 'dart:convert';
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/features/receipts/data/receipt_images.dart';
import 'package:spendscope_app/features/receipts/data/receipts_api.dart';
import 'package:spendscope_app/features/receipts/data/shared_images.dart';
import 'package:spendscope_app/features/receipts/presentation/receipt_review_parts.dart';

import '../../helpers/fake_backend.dart';
import '../../helpers/fixtures.dart';
import '../../helpers/pump_app.dart';

/// A real 1 x 1 PNG, so previews decode.
final Uint8List onePixelPng = base64Decode(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==',
);

/// The device's camera, picker and clipboard, as the test says.
class FakeImageSource implements ReceiptImageSource {
  FakeImageSource({this.android = true});

  final bool android;
  PickedImage? next = PickedImage(bytes: onePixelPng, name: 'receipt.png');
  final List<String> used = [];

  @override
  bool get canTakePhoto => android;

  @override
  bool get canPaste => !android;

  @override
  bool get canDrop => !android;

  Future<PickedImage?> _give(String how) async {
    used.add(how);
    return next;
  }

  @override
  Future<PickedImage?> takePhoto() => _give('camera');

  @override
  Future<PickedImage?> pickImage() => _give('picker');

  @override
  Future<PickedImage?> pasteImage() => _give('clipboard');

  @override
  Future<PickedImage> readFile(String path) async {
    used.add('file $path');
    return PickedImage(bytes: onePixelPng, name: 'shared.png');
  }
}

class FakeSharedImages implements SharedImageSource {
  FakeSharedImages(this.initial);

  final List<String> initial;
  bool handled = false;

  @override
  Future<List<String>> initialImagePaths() async => initial;

  @override
  Stream<List<String>> imagePaths() => const Stream.empty();

  @override
  Future<void> markHandled() async => handled = true;
}

Map<String, dynamic> receiptJson({
  String status = 'processed',
  String kind = 'receipt',
  Map<String, dynamic>? extracted,
  String? failureReason,
  String? transactionId,
  bool duplicate = false,
}) => {
  'id': 'r1',
  'kind': kind,
  'status': status,
  'content_type': 'image/png',
  'file_size_bytes': 68,
  'extracted': extracted,
  'failure_reason': failureReason,
  'transaction_id': transactionId,
  'created_at': '2026-12-08T09:12:44Z',
  'processed_at': null,
  'duplicate': duplicate,
};

const Map<String, dynamic> supermarket = {
  'merchant': 'FRESH MART SUPERMARKET',
  'date': '2026-11-29',
  'total': '566.00',
  'tax': '25.72',
  'currency': 'INR',
  'warnings': <String>[],
};

final Map<String, dynamic> food = categoryJson(id: 'c-food', name: 'Food');

/// The signed-in app with a backend that reads receipt r1 as [read] after one
/// "still reading" answer.
Future<({FakeBackend backend, FakeImageSource images})> openApp(
  WidgetTester tester, {
  Map<String, dynamic>? read,
  Map<String, dynamic>? uploaded,
  bool android = true,
  SharedImageSource sharedImages = const NoSharedImages(),
}) async {
  final session = savedSession();
  final images = FakeImageSource(android: android);
  var polls = 0;
  session.backend
    ..reply('GET', 'categories', 200, {
      'items': [food],
    })
    ..reply('POST', 'receipts', 202, uploaded ?? receiptJson(status: 'pending'))
    ..on(
      'GET',
      'receipts/r1',
      (_) => FakeResponse(
        200,
        polls++ == 0
            ? receiptJson(status: 'processing')
            : (read ?? receiptJson(extracted: supermarket)),
      ),
    )
    ..reply(
      'POST',
      'receipts/r1/reprocess',
      202,
      receiptJson(status: 'pending'),
    )
    ..on(
      'POST',
      'receipts/r1/confirm',
      (_) => FakeResponse(
        201,
        transactionJson(id: 't-new', amount: '566.00', category: food),
      ),
    );
  await pumpSpendScopeApp(
    tester,
    size: android ? phoneSize : desktopSize,
    backend: session.backend,
    tokenStore: session.store,
    sharedImages: sharedImages,
    overrides: [receiptImageSourceProvider.overrideWithValue(images)],
  );
  return (backend: session.backend, images: images);
}

Future<void> openScanner(WidgetTester tester) async {
  await openSection(tester, 'Transactions');
  await tapAndSettle(tester, find.byTooltip('Scan receipt'));
}

Future<void> choose(WidgetTester tester, String field, String option) async {
  await tapAndSettle(tester, find.text(field));
  await tapAndSettle(tester, find.text(option).last);
}

String fieldText(WidgetTester tester, String label) =>
    tester.widget<TextFormField>(fieldLabelled(label)).controller!.text;

void main() {
  testWidgets('takes a photo, shows what was read and saves it on confirm', (
    tester,
  ) async {
    final (:backend, :images) = await openApp(tester);
    await openScanner(tester);

    expect(find.text('Choose from gallery'), findsOneWidget);
    await tapAndSettle(tester, find.text('Take photo'));

    expect(images.used, ['camera']);
    final upload = backend.requestsTo('POST', 'receipts').single;
    expect(upload.data, isA<Object>()); // multipart form with the image
    expect(find.text('Check receipt'), findsOneWidget);
    expect(fieldText(tester, 'Amount'), '566.00');
    expect(fieldText(tester, 'Merchant (optional)'), 'FRESH MART SUPERMARKET');
    expect(find.text(Dates.short(DateTime(2026, 11, 29))), findsOneWidget);
    expect(find.textContaining('Filled in from your receipt'), findsOneWidget);

    await choose(tester, 'Category', 'Food');
    await tapAndSettle(tester, find.widgetWithText(FilledButton, 'Save'));

    expect(backend.lastBody('POST', 'receipts/r1/confirm'), {
      'type': 'expense',
      'amount': '566.00',
      'occurred_on': '2026-11-29',
      'category_id': 'c-food',
      'merchant': 'FRESH MART SUPERMARKET',
    });
    expect(backend.requestsTo('POST', 'transactions'), isEmpty);
    expect(find.text('Expense added from the receipt'), findsOneWidget);
    expect(transactionsScreen(), findsOneWidget);
  });

  testWidgets('a failed UPI payment is flagged and its amount left empty', (
    tester,
  ) async {
    await openApp(
      tester,
      read: receiptJson(
        kind: 'upi_screenshot',
        extracted: {
          'payee_name': 'City Medicals',
          'amount': '899.00',
          'date': '2026-12-04',
          'payment_status': 'failed',
          'warnings': ['payment_failed'],
        },
      ),
    );
    await openScanner(tester);
    await tapAndSettle(tester, find.text('Choose from gallery'));

    expect(
      find.text(receiptWarningMessages['payment_failed']!),
      findsOneWidget,
    );
    expect(fieldText(tester, 'Amount'), isEmpty);
    expect(fieldText(tester, 'Merchant (optional)'), 'City Medicals');
    expect(find.text('UPI'), findsOneWidget); // payment method pre-chosen
  });

  testWidgets('when reading fails, Try again reads it again', (tester) async {
    final (:backend, images: _) = await openApp(
      tester,
      read: receiptJson(
        status: 'failed',
        failureReason: 'The receipt could not be read automatically.',
      ),
    );
    await openScanner(tester);
    await tapAndSettle(tester, find.text('Take photo'));

    expect(
      find.text('The receipt could not be read automatically.'),
      findsOneWidget,
    );
    backend.on(
      'GET',
      'receipts/r1',
      (_) => FakeResponse(200, receiptJson(extracted: supermarket)),
    );
    await tapAndSettle(tester, find.text('Try again'));

    expect(backend.requestsTo('POST', 'receipts/r1/reprocess'), hasLength(1));
    expect(fieldText(tester, 'Amount'), '566.00');
  });

  testWidgets('when reading fails, the details can be entered by hand', (
    tester,
  ) async {
    await openApp(
      tester,
      read: receiptJson(status: 'failed', failureReason: 'Could not read.'),
    );
    await openScanner(tester);
    await tapAndSettle(tester, find.text('Take photo'));
    await tapAndSettle(tester, find.text('Enter details yourself'));

    expect(find.text('Check receipt'), findsOneWidget);
    expect(fieldText(tester, 'Amount'), isEmpty);
  });

  testWidgets('the same image again reuses the first scan', (tester) async {
    final (:backend, images: _) = await openApp(
      tester,
      uploaded: receiptJson(extracted: supermarket, duplicate: true),
    );
    await openScanner(tester);
    await tapAndSettle(tester, find.text('Take photo'));

    expect(
      find.text('You scanned this image before; using that scan.'),
      findsOneWidget,
    );
    // Already read: no waiting, straight to the review, which loads it once.
    expect(backend.requestsTo('GET', 'receipts/r1'), hasLength(1));
    expect(find.text('Check receipt'), findsOneWidget);
  });

  testWidgets('an already saved receipt links to its transaction', (
    tester,
  ) async {
    await openApp(
      tester,
      uploaded: receiptJson(
        status: 'confirmed',
        transactionId: 't1',
        duplicate: true,
      ),
    );
    await openScanner(tester);
    await tapAndSettle(tester, find.text('Take photo'));

    expect(
      find.text('This receipt is already saved as a transaction.'),
      findsOneWidget,
    );
    expect(find.text('Open the transaction'), findsOneWidget);
  });

  testWidgets('a file that is not an image is refused before sending', (
    tester,
  ) async {
    final (:backend, :images) = await openApp(tester);
    images.next = PickedImage(
      bytes: Uint8List.fromList(utf8.encode('not an image')),
      name: 'notes.txt',
    );
    await openScanner(tester);
    await tapAndSettle(tester, find.text('Choose from gallery'));

    expect(
      find.textContaining('not an image SpendScope can read'),
      findsOneWidget,
    );
    expect(backend.requestsTo('POST', 'receipts'), isEmpty);
    await tapAndSettle(tester, find.text('Choose another image'));
    expect(find.text('Take photo'), findsOneWidget);
  });

  testWidgets('cancelling the camera changes nothing', (tester) async {
    final (:backend, :images) = await openApp(tester);
    images.next = null;
    await openScanner(tester);
    await tapAndSettle(tester, find.text('Take photo'));

    expect(backend.requestsTo('POST', 'receipts'), isEmpty);
    expect(find.text('Take photo'), findsOneWidget);
  });

  testWidgets('on Windows: a drop zone, a file picker, and paste with Ctrl+V', (
    tester,
  ) async {
    final (:backend, :images) = await openApp(tester, android: false);
    await openScanner(tester);

    expect(find.text('Take photo'), findsNothing);
    expect(find.text('Drop a receipt image here'), findsOneWidget);
    expect(find.text('Choose image'), findsOneWidget);
    expect(find.text('Paste image (Ctrl+V)'), findsOneWidget);

    await tester.sendKeyDownEvent(LogicalKeyboardKey.controlLeft);
    await tester.sendKeyEvent(LogicalKeyboardKey.keyV);
    await tester.sendKeyUpEvent(LogicalKeyboardKey.controlLeft);
    await tester.pumpAndSettle();

    expect(images.used, ['clipboard']);
    expect(backend.requestsTo('POST', 'receipts'), hasLength(1));
    expect(find.text('Check receipt'), findsOneWidget);
  });

  testWidgets('an image shared to SpendScope opens straight in the scanner', (
    tester,
  ) async {
    final shared = FakeSharedImages(['/data/shared/receipt.jpg']);
    final (:backend, :images) = await openApp(tester, sharedImages: shared);

    expect(images.used, ['file /data/shared/receipt.jpg']);
    expect(shared.handled, isTrue);
    expect(backend.requestsTo('POST', 'receipts'), hasLength(1));
    expect(find.text('Check receipt'), findsOneWidget);
  });

  testWidgets('Read again on the review screen reads the image again', (
    tester,
  ) async {
    final (:backend, images: _) = await openApp(tester);
    await openScanner(tester);
    await tapAndSettle(tester, find.text('Take photo'));

    await tapAndSettle(tester, find.byTooltip('Read the receipt again'));

    expect(backend.requestsTo('POST', 'receipts/r1/reprocess'), hasLength(1));
    expect(find.text('Check receipt'), findsOneWidget);
  });

  group('prepareForUpload', () {
    testWidgets('sends JPEG and PNG as they are', (tester) async {
      final png = await prepareForUpload(
        PickedImage(bytes: onePixelPng, name: 'shot.png'),
      );
      expect(png.contentType, 'image/png');
      expect(png.bytes, same(onePixelPng));

      final jpeg = await prepareForUpload(
        PickedImage(
          bytes: Uint8List.fromList([0xFF, 0xD8, 0xFF, 0xE0, 1, 2, 3]),
          name: 'photo.jpeg',
        ),
      );
      expect(jpeg.contentType, 'image/jpeg');
      expect(jpeg.fileName, 'photo.jpg');
    });

    testWidgets('turns a pasted Windows bitmap into a PNG', (tester) async {
      // A 1 x 1 BMP, as the Windows clipboard gives it.
      final bmp = Uint8List.fromList([
        0x42, 0x4D, 58, 0, 0, 0, 0, 0, 0, 0, 54, 0, 0, 0, //
        40, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 24, 0, //
        0, 0, 0, 0, 4, 0, 0, 0, 0x13, 0x0B, 0, 0, 0x13, 0x0B, 0, 0, //
        0, 0, 0, 0, 0, 0, 0, 0, //
        0, 0, 255, 0, //
      ]);

      final upload = (await tester.runAsync(
        () =>
            prepareForUpload(PickedImage(bytes: bmp, name: 'pasted-image.bmp')),
      ))!;

      expect(upload.contentType, 'image/png');
      expect(upload.fileName, 'pasted-image.png');
      expect(upload.bytes.sublist(0, 4), [0x89, 0x50, 0x4E, 0x47]);
    });

    testWidgets('refuses images over 10 MB', (tester) async {
      final big = Uint8List(maxReceiptImageBytes + 1)
        ..setAll(0, [0xFF, 0xD8, 0xFF]);

      expect(
        () => prepareForUpload(PickedImage(bytes: big, name: 'big.jpg')),
        throwsA(isA<UnsupportedImage>()),
      );
    });
  });

  group('ReceiptDraft', () {
    test('a receipt suggests total, date and merchant', () {
      final draft = ReceiptDraft.fromReceipt(
        Receipt.fromJson(receiptJson(extracted: supermarket)),
      );

      expect(draft.amount, '566.00');
      expect(draft.date, DateTime(2026, 11, 29));
      expect(draft.merchant, 'FRESH MART SUPERMARKET');
      expect(draft.paymentMethod, isNull);
    });

    test('a pending UPI payment is not pre-filled as an expense', () {
      final draft = ReceiptDraft.fromReceipt(
        Receipt.fromJson(
          receiptJson(
            kind: 'upi_screenshot',
            extracted: {
              'payee_name': 'Fresh Mart',
              'amount': '450.00',
              'warnings': ['payment_pending'],
            },
          ),
        ),
      );

      expect(draft.amount, isNull);
      expect(draft.merchant, 'Fresh Mart');
      expect(draft.paymentMethod, 'upi');
      expect(draft.warnings, ['payment_pending']);
    });

    test('an unread receipt gives an empty draft', () {
      final draft = ReceiptDraft.fromReceipt(
        Receipt.fromJson(receiptJson(status: 'failed')),
      );

      expect(draft.amount, isNull);
      expect(draft.warnings, isEmpty);
    });
  });

  test('a shared or dropped file keeps its name', () async {
    final directory = Directory.systemTemp.createTempSync('spendscope-test');
    addTearDown(() => directory.deleteSync(recursive: true));
    final file = File('${directory.path}${Platform.pathSeparator}r.png')
      ..writeAsBytesSync(onePixelPng);

    final image = await DeviceReceiptImageSource().readFile(file.path);

    expect(image.name, 'r.png');
    expect(image.bytes, onePixelPng);
  });
}
