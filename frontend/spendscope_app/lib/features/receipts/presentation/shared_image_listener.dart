import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/features/receipts/data/shared_images.dart';

/// Listens for shared images for the whole life of the app and stores the
/// latest in [pendingSharedImageProvider].
class SharedImageListener extends ConsumerStatefulWidget {
  const SharedImageListener({super.key, required this.child});

  final Widget child;

  @override
  ConsumerState<SharedImageListener> createState() =>
      _SharedImageListenerState();
}

class _SharedImageListenerState extends ConsumerState<SharedImageListener> {
  StreamSubscription<List<String>>? _subscription;

  @override
  void initState() {
    super.initState();
    final source = ref.read(sharedImageSourceProvider);
    _subscription = source.imagePaths().listen(
      (paths) => _offer(source, paths),
      // A missing plugin or a broken share must never stop the app.
      onError: (Object _) {},
    );
    unawaited(
      source
          .initialImagePaths()
          .then((paths) => _offer(source, paths))
          // Without the plugin (tests, other platforms) there is nothing shared.
          .catchError((Object _) {}),
    );
  }

  void _offer(SharedImageSource source, List<String> paths) {
    if (paths.isEmpty || !mounted) {
      return;
    }
    ref.read(pendingSharedImageProvider.notifier).offer(paths.first);
    unawaited(source.markHandled());
  }

  @override
  void dispose() {
    unawaited(_subscription?.cancel());
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => widget.child;
}

/// Opens a pending shared image for scanning once the user is in the
/// signed-in area (it wraps the home sections).
class SharedImageOpener extends ConsumerStatefulWidget {
  const SharedImageOpener({
    super.key,
    required this.onImage,
    required this.child,
  });

  /// Called with the shared file's path.
  final void Function(BuildContext context, String path) onImage;
  final Widget child;

  @override
  ConsumerState<SharedImageOpener> createState() => _SharedImageOpenerState();
}

class _SharedImageOpenerState extends ConsumerState<SharedImageOpener> {
  @override
  void initState() {
    super.initState();
    // An image shared before signing in, or while a form was open.
    WidgetsBinding.instance.addPostFrameCallback((_) => _open());
  }

  void _open() {
    if (!mounted || ref.read(pendingSharedImageProvider) == null) {
      return;
    }
    final path = ref.read(pendingSharedImageProvider.notifier).take();
    if (path != null) {
      widget.onImage(context, path);
    }
  }

  @override
  Widget build(BuildContext context) {
    ref.listen(pendingSharedImageProvider, (_, path) {
      if (path != null) {
        _open();
      }
    });
    return widget.child;
  }
}
