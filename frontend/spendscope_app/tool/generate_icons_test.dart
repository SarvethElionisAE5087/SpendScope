// Draws the SpendScope app icons from the same painter as the in-app logo
// (T-406, T-405). Run when the logo changes; not part of `flutter test`:
//
//   flutter test tool/generate_icons_test.dart
//
// Writes the Android launcher icons (legacy and adaptive), the Windows
// app_icon.ico and the 512 px logo used for the MSIX package.
import 'dart:io';
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/theme/app_colors.dart';
import 'package:spendscope_app/core/widgets/spendscope_logo.dart';

const String res = 'android/app/src/main/res';

/// Android densities and their scale from the 1x (mdpi) size.
const Map<String, double> densities = {
  'mdpi': 1,
  'hdpi': 1.5,
  'xhdpi': 2,
  'xxhdpi': 3,
  'xxxhdpi': 4,
};

Future<Uint8List> render(int size, void Function(Canvas, double) draw) async {
  final recorder = ui.PictureRecorder();
  draw(Canvas(recorder), size.toDouble());
  final image = await recorder.endRecording().toImage(size, size);
  final png = await image.toByteData(format: ui.ImageByteFormat.png);
  return png!.buffer.asUint8List();
}

/// The full icon: the gradient tile with the mark, inset by [margin].
void tile(Canvas canvas, double size, {double margin = 0}) {
  final side = size - 2 * margin;
  final rect = Rect.fromLTWH(margin, margin, side, side);
  canvas.drawRRect(
    RRect.fromRectAndRadius(rect, Radius.circular(side * 0.22)),
    Paint()
      ..shader = const LinearGradient(
        begin: Alignment.topLeft,
        end: Alignment.bottomRight,
        colors: [AppColors.emerald400, AppColors.emerald700],
      ).createShader(rect),
  );
  canvas
    ..save()
    ..translate(margin, margin);
  const SpendScopeMarkPainter().paint(canvas, Size.square(side));
  canvas.restore();
}

/// The adaptive icon foreground: the mark alone, inside the 66 dp safe zone
/// of the 108 dp canvas.
void foreground(Canvas canvas, double size) {
  final side = size * 0.6;
  canvas
    ..save()
    ..translate((size - side) / 2, (size - side) / 2);
  const SpendScopeMarkPainter().paint(canvas, Size.square(side));
  canvas.restore();
}

/// An .ico file holding PNG images (supported since Windows Vista).
Uint8List ico(Map<int, Uint8List> images) {
  final header = BytesBuilder()..add(_u16(0) + _u16(1) + _u16(images.length));
  final data = BytesBuilder();
  var offset = 6 + 16 * images.length;
  for (final MapEntry(key: size, value: png) in images.entries) {
    header
      ..add([size >= 256 ? 0 : size, size >= 256 ? 0 : size, 0, 0])
      ..add(_u16(1) + _u16(32) + _u32(png.length) + _u32(offset));
    data.add(png);
    offset += png.length;
  }
  return (header..add(data.takeBytes())).takeBytes();
}

List<int> _u16(int v) => [v & 0xff, v >> 8 & 0xff];
List<int> _u32(int v) => [..._u16(v & 0xffff), ..._u16(v >> 16)];

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('generate app icons', () async {
    for (final MapEntry(key: name, value: scale) in densities.entries) {
      final legacy = (48 * scale).round();
      File('$res/mipmap-$name/ic_launcher.png').writeAsBytesSync(
        await render(legacy, (c, s) => tile(c, s, margin: s / 24)),
      );
      final adaptive = (108 * scale).round();
      File('$res/mipmap-$name/ic_launcher_foreground.png')
          .writeAsBytesSync(await render(adaptive, foreground));
    }
    File('windows/runner/resources/app_icon.ico').writeAsBytesSync(
      ico({
        for (final size in [16, 24, 32, 48, 64, 128, 256])
          size: await render(size, tile),
      }),
    );
    File('windows/packaging/spendscope_logo.png')
        .writeAsBytesSync(await render(512, tile));
  });
}
