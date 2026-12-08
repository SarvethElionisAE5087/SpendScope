import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Saves bytes to a file the user chooses with the system save dialog
/// (Android and Windows). Tests replace it through [fileSaverProvider].
abstract interface class FileSaver {
  /// Returns false when the user cancels the dialog.
  Future<bool> save({
    required String fileName,
    required Uint8List bytes,
    required String mimeType,
  });
}

class FilePickerSaver implements FileSaver {
  const FilePickerSaver();

  @override
  Future<bool> save({
    required String fileName,
    required Uint8List bytes,
    required String mimeType,
  }) async =>
      await FilePicker.saveFile(
        fileName: fileName,
        bytes: bytes,
        mimeType: mimeType,
      ) !=
      null;
}

final fileSaverProvider = Provider<FileSaver>((ref) => const FilePickerSaver());
