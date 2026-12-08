import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';

/// What each warning from the server means for the user
/// (docs/API_DOCUMENTATION.md §3.12).
const Map<String, String> receiptWarningMessages = {
  'payment_failed':
      'This screenshot shows a failed payment, so the amount is not filled '
      'in. Save it only if money really left your account.',
  'payment_pending':
      'This payment was still pending in the screenshot, so the amount is not '
      'filled in. Check that it went through before saving.',
  'duplicate_upi_reference':
      'You scanned another screenshot of this payment before. Check your '
      'transactions so it is not counted twice.',
  'no_text_found':
      'No text could be read from this image. Enter the details yourself.',
};

/// The scanned image at the top of the review form.
class ReceiptImagePreview extends StatelessWidget {
  const ReceiptImagePreview({super.key, required this.image});

  final Future<Uint8List>? image;

  @override
  Widget build(BuildContext context) => ConstrainedBox(
    constraints: const BoxConstraints(maxHeight: 240),
    child: FutureBuilder<Uint8List>(
      future: image,
      builder: (context, snapshot) => switch (snapshot) {
        AsyncSnapshot(:final data?) => Image.memory(
          data,
          fit: BoxFit.contain,
          semanticLabel: 'The scanned receipt',
          errorBuilder: (_, _, _) => const SizedBox.shrink(),
        ),
        AsyncSnapshot(hasError: true) => const SizedBox.shrink(),
        _ => const SizedBox(
          height: 120,
          child: Center(child: CircularProgressIndicator()),
        ),
      },
    ),
  );
}

/// The server's warnings, or a reminder to check what was read.
class ReceiptWarnings extends StatelessWidget {
  const ReceiptWarnings({super.key, required this.codes});

  final List<String> codes;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final messages = [for (final code in codes) ?receiptWarningMessages[code]];
    if (messages.isEmpty) {
      return Text(
        'Filled in from your receipt. Check each detail and choose a '
        'category before saving.',
        style: theme.textTheme.bodyMedium,
      );
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final message in messages)
          Card(
            color: theme.colorScheme.tertiaryContainer,
            margin: const EdgeInsets.only(bottom: 8),
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(
                    Icons.warning_amber_rounded,
                    color: theme.colorScheme.onTertiaryContainer,
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      message,
                      style: theme.textTheme.bodyMedium?.copyWith(
                        color: theme.colorScheme.onTertiaryContainer,
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
      ],
    );
  }
}
