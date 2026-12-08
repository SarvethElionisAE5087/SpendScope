import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:receive_sharing_intent/receive_sharing_intent.dart';

/// Images other apps share to SpendScope (Android "Share", T-520).
/// Tests and other platforms use [NoSharedImages].
abstract interface class SharedImageSource {
  /// Images shared while the app was closed (they started it).
  Future<List<String>> initialImagePaths();

  /// Images shared while the app is running.
  Stream<List<String>> imagePaths();

  /// Forget the shared images once they are taken care of.
  Future<void> markHandled();
}

class NoSharedImages implements SharedImageSource {
  const NoSharedImages();

  @override
  Future<List<String>> initialImagePaths() async => const [];

  @override
  Stream<List<String>> imagePaths() => const Stream.empty();

  @override
  Future<void> markHandled() async {}
}

class AndroidSharedImages implements SharedImageSource {
  const AndroidSharedImages();

  static List<String> _images(List<SharedMediaFile> files) => [
    for (final file in files)
      if (file.type == SharedMediaType.image) file.path,
  ];

  @override
  Future<List<String>> initialImagePaths() async =>
      _images(await ReceiveSharingIntent.instance.getInitialMedia());

  @override
  Stream<List<String>> imagePaths() =>
      ReceiveSharingIntent.instance.getMediaStream().map(_images);

  @override
  Future<void> markHandled() async {
    await ReceiveSharingIntent.instance.reset();
  }
}

final sharedImageSourceProvider = Provider<SharedImageSource>(
  (ref) => !kIsWeb && defaultTargetPlatform == TargetPlatform.android
      ? const AndroidSharedImages()
      : const NoSharedImages(),
);

/// The path of the latest image shared to SpendScope, until a signed-in screen
/// opens it for scanning. Kept here, so an image shared before signing in, or
/// while a full-screen form is open, is not lost.
class PendingSharedImage extends Notifier<String?> {
  @override
  String? build() => null;

  void offer(String path) => state = path;

  /// Returns the pending path and clears it.
  String? take() {
    final path = state;
    state = null;
    return path;
  }
}

final pendingSharedImageProvider =
    NotifierProvider<PendingSharedImage, String?>(PendingSharedImage.new);
