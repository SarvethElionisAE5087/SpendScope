import 'dart:async';
import 'dart:io';

import 'package:desktop_drop/desktop_drop.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/core/layout/app_layout.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/widgets/error_banner.dart';
import 'package:spendscope_app/core/widgets/form_page.dart';
import 'package:spendscope_app/features/receipts/data/receipt_images.dart';
import 'package:spendscope_app/features/receipts/data/receipts_api.dart';

/// How the scan screen starts, when not with the image choices.
sealed class ScanStart {
  const ScanStart();
}

/// An image another app shared to SpendScope (Android).
class ScanSharedFile extends ScanStart {
  const ScanSharedFile(this.path);

  final String path;
}

/// A receipt that is being read again ("Read again" on the review screen).
class ScanExistingReceipt extends ScanStart {
  const ScanExistingReceipt(this.receiptId);

  final String receiptId;
}

/// How often and how long the screen asks whether the image has been read.
/// The server usually needs about a second.
const Duration receiptPollInterval = Duration(seconds: 1);
const int receiptPollAttempts = 30;

enum _Stage { choose, sending, reading, failed, slow, problem, confirmed }

/// Scan a paper receipt or a UPI payment screenshot (T-510, T-520): choose
/// an image, send it, wait while the server reads it, then check the details
/// on the review screen. Nothing is saved as a transaction before that.
class ScanReceiptScreen extends ConsumerStatefulWidget {
  const ScanReceiptScreen({super.key, this.start});

  final ScanStart? start;

  @override
  ConsumerState<ScanReceiptScreen> createState() => _ScanReceiptScreenState();
}

class _ScanReceiptScreenState extends ConsumerState<ScanReceiptScreen> {
  _Stage _stage = _Stage.choose;
  Uint8List? _preview;
  Receipt? _receipt;
  String? _message;
  bool _dragging = false;

  ReceiptsApi get _api => ref.read(receiptsApiProvider);
  ReceiptImageSource get _source => ref.read(receiptImageSourceProvider);

  @override
  void initState() {
    super.initState();
    switch (widget.start) {
      case ScanSharedFile(:final path):
        unawaited(_sendSharedFile(path));
      case ScanExistingReceipt(:final receiptId):
        _stage = _Stage.reading;
        unawaited(_readAgain(receiptId));
      case null:
        break;
    }
  }

  void _close() => context.go(AppRoutes.transactions);

  void _show(_Stage stage, {String? message}) {
    if (mounted) {
      setState(() {
        _stage = stage;
        _message = message;
      });
    }
  }

  Future<void> _sendSharedFile(String path) async {
    try {
      await _send(await _source.readFile(path));
    } on FileSystemException {
      _show(
        _Stage.problem,
        message: 'The shared image could not be opened. Try sharing it again.',
      );
    }
  }

  /// Runs one of the image choices; does nothing if the user cancels.
  Future<void> _choose(Future<PickedImage?> Function() pick) async {
    if (_stage == _Stage.sending || _stage == _Stage.reading) {
      return;
    }
    final PickedImage? image;
    try {
      image = await pick();
    } on PlatformException {
      _show(
        _Stage.problem,
        message:
            'SpendScope could not get the image. Check that it may use '
            'the camera and photos, then try again.',
      );
      return;
    }
    if (image != null) {
      await _send(image);
    }
  }

  Future<void> _send(PickedImage image) async {
    setState(() {
      _stage = _Stage.sending;
      _message = null;
      _preview = image.bytes;
    });
    try {
      final upload = await _api.upload(await prepareForUpload(image));
      _receipt = upload.receipt;
      if (upload.duplicate && mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('You scanned this image before; using that scan.'),
          ),
        );
      }
      await _settle(upload.receipt);
    } on UnsupportedImage catch (error) {
      _show(_Stage.problem, message: error.message);
    } on ApiException catch (error) {
      _show(_Stage.problem, message: error.message);
    }
  }

  /// Asks until the server has read the image, then moves on.
  Future<void> _watch(String receiptId) async {
    _show(_Stage.reading);
    try {
      for (var attempt = 0; attempt < receiptPollAttempts; attempt++) {
        final receipt = await _api.get(receiptId);
        _receipt = receipt;
        if (!receipt.isReading) {
          await _settle(receipt);
          return;
        }
        await Future<void>.delayed(receiptPollInterval);
        if (!mounted) {
          return;
        }
      }
      _show(_Stage.slow);
    } on ApiException catch (error) {
      _show(_Stage.problem, message: error.message);
    }
  }

  Future<void> _settle(Receipt receipt) async {
    if (receipt.isReading) {
      return _watch(receipt.id);
    }
    if (receipt.isConfirmed) {
      return _show(_Stage.confirmed);
    }
    if (receipt.status == 'failed') {
      return _show(_Stage.failed, message: receipt.failureReason);
    }
    _review(receipt.id);
  }

  void _review(String receiptId) {
    if (mounted) {
      context.go(AppRoutes.receiptReview(receiptId));
    }
  }

  /// Asks the server to read the image again, then waits for the result.
  Future<void> _readAgain(String receiptId) async {
    _show(_Stage.reading);
    try {
      _receipt = await _api.reprocess(receiptId);
    } on ApiException catch (error) {
      return _show(_Stage.problem, message: error.message);
    }
    await _watch(receiptId);
  }

  void _startOver() => setState(() {
    _stage = _Stage.choose;
    _message = null;
    _preview = null;
    _receipt = null;
  });

  Future<void> _dropped(DropDoneDetails details) async {
    setState(() => _dragging = false);
    final file = details.files.firstOrNull;
    if (file != null) {
      await _choose(() => _source.readFile(file.path));
    }
  }

  @override
  Widget build(BuildContext context) {
    final source = ref.watch(receiptImageSourceProvider);
    Widget page = FormPage(
      title: 'Scan receipt',
      maxWidth: AppLayout.singleColumnMaxWidth,
      leading: BackButton(onPressed: _close),
      child: switch (_stage) {
        _Stage.choose => _choices(source),
        _ => _progress(context),
      },
    );
    if (source.canPaste) {
      page = CallbackShortcuts(
        bindings: {
          const SingleActivator(LogicalKeyboardKey.keyV, control: true): () =>
              unawaited(_choose(_source.pasteImage)),
        },
        child: Focus(autofocus: true, child: page),
      );
    }
    return page;
  }

  Widget _choices(ReceiptImageSource source) {
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(
          'Scan a paper receipt or a UPI payment screenshot. SpendScope reads '
          'the amount, date and merchant, and you check them before anything '
          'is saved.',
          style: theme.textTheme.bodyLarge,
        ),
        const SizedBox(height: 24),
        if (source.canTakePhoto) ...[
          FilledButton.icon(
            onPressed: () => _choose(_source.takePhoto),
            icon: const Icon(Icons.photo_camera_outlined),
            label: const Text('Take photo'),
          ),
          const SizedBox(height: 12),
        ],
        if (source.canDrop) ...[_dropZone(theme), const SizedBox(height: 12)],
        OutlinedButton.icon(
          onPressed: () => _choose(_source.pickImage),
          icon: const Icon(Icons.photo_library_outlined),
          label: Text(
            source.canTakePhoto ? 'Choose from gallery' : 'Choose image',
          ),
        ),
        if (source.canPaste) ...[
          const SizedBox(height: 12),
          OutlinedButton.icon(
            onPressed: () => _choose(_source.pasteImage),
            icon: const Icon(Icons.content_paste_outlined),
            label: const Text('Paste image (Ctrl+V)'),
          ),
        ],
        const SizedBox(height: 24),
        Text(
          'Images are kept privately for you and deleted with the receipt or '
          'your account. Phone numbers, UPI IDs and account digits are hidden '
          'before any text is stored.',
          style: theme.textTheme.bodySmall,
        ),
      ],
    );
  }

  Widget _dropZone(ThemeData theme) => DropTarget(
    onDragEntered: (_) => setState(() => _dragging = true),
    onDragExited: (_) => setState(() => _dragging = false),
    onDragDone: (details) => unawaited(_dropped(details)),
    child: Semantics(
      label: 'Drop an image of a receipt here',
      child: Container(
        height: 140,
        alignment: Alignment.center,
        decoration: BoxDecoration(
          color: _dragging
              ? theme.colorScheme.primaryContainer
              : theme.colorScheme.surfaceContainerHighest,
          border: Border.all(
            color: _dragging
                ? theme.colorScheme.primary
                : theme.colorScheme.outline,
          ),
          borderRadius: BorderRadius.circular(12),
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              Icons.file_download_outlined,
              color: theme.colorScheme.primary,
            ),
            const SizedBox(height: 8),
            Text(
              _dragging ? 'Release to scan' : 'Drop a receipt image here',
              style: theme.textTheme.titleSmall,
            ),
          ],
        ),
      ),
    ),
  );

  Widget _progress(BuildContext context) {
    final theme = Theme.of(context);
    final preview = _preview;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (preview != null)
          ConstrainedBox(
            constraints: const BoxConstraints(maxHeight: 280),
            child: Image.memory(
              preview,
              fit: BoxFit.contain,
              semanticLabel: 'The chosen receipt image',
              errorBuilder: (_, _, _) => const SizedBox.shrink(),
            ),
          ),
        const SizedBox(height: 24),
        ...switch (_stage) {
          _Stage.sending || _Stage.reading => [
            const Center(child: CircularProgressIndicator()),
            const SizedBox(height: 16),
            Text(
              _stage == _Stage.sending
                  ? 'Sending the image…'
                  : 'Reading the receipt…',
              textAlign: TextAlign.center,
              style: theme.textTheme.titleMedium,
            ),
          ],
          _Stage.failed => [
            ErrorBanner(
              message:
                  _message ??
                  'The receipt could not be read. Enter the details yourself.',
            ),
            const SizedBox(height: 16),
            FilledButton(
              onPressed: () => _review(_receipt!.id),
              child: const Text('Enter details yourself'),
            ),
            const SizedBox(height: 12),
            OutlinedButton(
              onPressed: () => unawaited(_readAgain(_receipt!.id)),
              child: const Text('Try again'),
            ),
          ],
          _Stage.slow => [
            Text(
              'Still reading the receipt. This can take a little longer when '
              'the server is busy.',
              style: theme.textTheme.bodyLarge,
            ),
            const SizedBox(height: 16),
            FilledButton(
              onPressed: () => unawaited(_watch(_receipt!.id)),
              child: const Text('Check again'),
            ),
            const SizedBox(height: 12),
            OutlinedButton(
              onPressed: () => _review(_receipt!.id),
              child: const Text('Enter details yourself'),
            ),
          ],
          _Stage.confirmed => [
            Text(
              'This receipt is already saved as a transaction.',
              style: theme.textTheme.bodyLarge,
            ),
            const SizedBox(height: 16),
            FilledButton(
              onPressed: () =>
                  context.go(AppRoutes.transaction(_receipt!.transactionId!)),
              child: const Text('Open the transaction'),
            ),
          ],
          _Stage.problem => [
            ErrorBanner(message: _message ?? 'Something went wrong.'),
            const SizedBox(height: 16),
            FilledButton(
              onPressed: _startOver,
              child: const Text('Choose another image'),
            ),
          ],
          _Stage.choose => const <Widget>[],
        },
      ],
    );
  }
}
