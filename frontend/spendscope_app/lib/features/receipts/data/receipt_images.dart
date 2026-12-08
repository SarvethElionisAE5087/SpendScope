import 'dart:io';
import 'dart:ui' as ui;

import 'package:file_picker/file_picker.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';
import 'package:pasteboard/pasteboard.dart';

import 'package:spendscope_app/features/receipts/data/receipts_api.dart';

/// The server's limit for one image (docs/SECURITY.md §7).
const int maxReceiptImageBytes = 10 * 1024 * 1024;

/// Photos are scaled to at most this many pixels on the longer side before
/// they are sent: enough for OCR, and much faster on mobile data
/// (docs/ARCHITECTURE.md §9, step 1).
const double maxCaptureSide = 2000;

/// An image the user chose, as it came from the device.
class PickedImage {
  const PickedImage({required this.bytes, required this.name});

  final Uint8List bytes;
  final String name;
}

/// Why an image cannot be sent; [message] is written for the user.
class UnsupportedImage implements Exception {
  const UnsupportedImage(this.message);

  final String message;
}

/// Where receipt images come from. Android: the camera and the photo picker.
/// Windows: a file dialog and the clipboard (drag and drop is in the scan
/// screen). Tests replace it through [receiptImageSourceProvider].
abstract interface class ReceiptImageSource {
  /// Whether this device can take a photo (Android).
  bool get canTakePhoto;

  /// Whether images can be pasted from the clipboard (Windows).
  bool get canPaste;

  /// Whether image files can be dropped onto the scan screen (Windows).
  bool get canDrop;

  /// Each returns null when the user cancels.
  Future<PickedImage?> takePhoto();
  Future<PickedImage?> pickImage();
  Future<PickedImage?> pasteImage();

  /// Reads an image file another app shared, or one dropped on the screen.
  /// Throws [FileSystemException] if it cannot be read.
  Future<PickedImage> readFile(String path);
}

class DeviceReceiptImageSource implements ReceiptImageSource {
  DeviceReceiptImageSource({TargetPlatform? platform})
    : _platform = platform ?? defaultTargetPlatform;

  final TargetPlatform _platform;
  final ImagePicker _picker = ImagePicker();

  bool get _android => !kIsWeb && _platform == TargetPlatform.android;

  @override
  bool get canTakePhoto => _android;

  bool get _windows => !kIsWeb && _platform == TargetPlatform.windows;

  @override
  bool get canPaste => _windows;

  @override
  bool get canDrop => _windows;

  Future<PickedImage?> _fromPicker(ImageSource source) async {
    final file = await _picker.pickImage(
      source: source,
      maxWidth: maxCaptureSide,
      maxHeight: maxCaptureSide,
      imageQuality: 85,
    );
    if (file == null) {
      return null;
    }
    return PickedImage(bytes: await file.readAsBytes(), name: file.name);
  }

  @override
  Future<PickedImage?> takePhoto() => _fromPicker(ImageSource.camera);

  @override
  Future<PickedImage?> pickImage() async {
    if (_android) {
      // The system photo picker: no storage permission needed.
      return _fromPicker(ImageSource.gallery);
    }
    final file = await FilePicker.pickFile(
      dialogTitle: 'Choose a receipt image',
      type: FileType.custom,
      allowedExtensions: const ['jpg', 'jpeg', 'png', 'bmp', 'webp'],
    );
    return file == null
        ? null
        : PickedImage(bytes: await file.readAsBytes(), name: file.name);
  }

  @override
  Future<PickedImage> readFile(String path) async => PickedImage(
    bytes: await File(path).readAsBytes(),
    // Android paths use "/", Windows paths "\".
    name: path.split(RegExp(r'[/\\]')).last,
  );

  @override
  Future<PickedImage?> pasteImage() async {
    // On Windows the clipboard image arrives as a BMP; prepareForUpload turns
    // it into a PNG.
    final bytes = await Pasteboard.image;
    return bytes == null
        ? null
        : PickedImage(bytes: bytes, name: 'pasted-image.bmp');
  }
}

final receiptImageSourceProvider = Provider<ReceiptImageSource>(
  (ref) => DeviceReceiptImageSource(),
);

bool _startsWith(Uint8List bytes, List<int> signature) =>
    bytes.length >= signature.length &&
    Iterable<int>.generate(signature.length)
        .every((i) => bytes[i] == signature[i]);

const List<int> _jpeg = [0xFF, 0xD8, 0xFF];
const List<int> _png = [0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A];

/// Turns a picked image into one the server accepts: JPEG and PNG go as they
/// are; BMP (a pasted screenshot on Windows), WebP and GIF become PNG.
/// Throws [UnsupportedImage] for anything else or anything over 10 MB.
Future<UploadImage> prepareForUpload(PickedImage image) async {
  final base = image.name.contains('.')
      ? image.name.substring(0, image.name.lastIndexOf('.'))
      : image.name;
  UploadImage result;
  if (_startsWith(image.bytes, _jpeg)) {
    result = UploadImage(
      bytes: image.bytes,
      fileName: '$base.jpg',
      contentType: 'image/jpeg',
    );
  } else if (_startsWith(image.bytes, _png)) {
    result = UploadImage(
      bytes: image.bytes,
      fileName: '$base.png',
      contentType: 'image/png',
    );
  } else {
    final png = await _toPng(image.bytes);
    if (png == null) {
      throw const UnsupportedImage(
        'This file is not an image SpendScope can read. Use a photo or a '
        'screenshot (JPEG or PNG).',
      );
    }
    result = UploadImage(
      bytes: png,
      fileName: '$base.png',
      contentType: 'image/png',
    );
  }
  if (result.bytes.length > maxReceiptImageBytes) {
    throw const UnsupportedImage(
      'This image is larger than 10 MB. Take a new photo, or crop the '
      'screenshot to the payment details.',
    );
  }
  return result;
}

/// Decodes any image format the Flutter engine knows and encodes it as PNG.
Future<Uint8List?> _toPng(Uint8List bytes) async {
  ui.Codec? codec;
  ui.Image? frame;
  try {
    codec = await ui.instantiateImageCodec(bytes);
    frame = (await codec.getNextFrame()).image;
    final data = await frame.toByteData(format: ui.ImageByteFormat.png);
    return data?.buffer.asUint8List();
  } on Exception {
    return null;
  } finally {
    frame?.dispose();
    codec?.dispose();
  }
}
