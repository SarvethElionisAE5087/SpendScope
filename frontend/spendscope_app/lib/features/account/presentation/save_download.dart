import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/files/file_saver.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/features/account/data/account_api.dart';

/// Downloads a file and lets the user choose where to save it, reporting the
/// result in a SnackBar (T-401, T-402). Nothing is said when the user cancels.
Future<void> saveDownload(
  WidgetRef ref,
  ScaffoldMessengerState messenger,
  Future<DownloadedFile> Function(AccountApi api) download,
  String mimeType,
) async {
  try {
    final file = await download(ref.read(accountApiProvider));
    final saved = await ref
        .read(fileSaverProvider)
        .save(fileName: file.fileName, bytes: file.bytes, mimeType: mimeType);
    if (saved) {
      messenger.showSnackBar(SnackBar(content: Text('Saved ${file.fileName}')));
    }
  } on ApiException catch (error) {
    messenger.showSnackBar(SnackBar(content: Text(error.message)));
  }
}
