import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/constants/brand.dart';
import 'package:spendscope_app/core/theme/app_colors.dart';

/// The SpendScope logo mark followed by the "SpendScope" wordmark.
class SpendScopeLogo extends StatelessWidget {
  const SpendScopeLogo({super.key, this.markSize = 40});

  final double markSize;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final style = theme.textTheme.titleLarge?.copyWith(
      fontWeight: FontWeight.w700,
      letterSpacing: -0.3,
      color: theme.colorScheme.onSurface,
    );

    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        SpendScopeLogoMark(size: markSize),
        SizedBox(width: markSize * 0.3),
        // Shrinks instead of wrapping when space is tight, for example with
        // very large system text on a small phone.
        Flexible(
          child: FittedBox(
            fit: BoxFit.scaleDown,
            alignment: AlignmentDirectional.centerStart,
            child: Text.rich(
              TextSpan(
                children: [
                  const TextSpan(text: 'Spend'),
                  TextSpan(
                    text: 'Scope',
                    style: TextStyle(color: theme.colorScheme.primary),
                  ),
                ],
              ),
              semanticsLabel: Brand.name,
              style: style,
            ),
          ),
        ),
      ],
    );
  }
}

/// The logo mark alone: a lens with a rising trend line on an emerald tile.
class SpendScopeLogoMark extends StatelessWidget {
  const SpendScopeLogoMark({super.key, this.size = 40});

  final double size;

  @override
  Widget build(BuildContext context) {
    // Decorative: the wordmark or screen title already names the app.
    return ExcludeSemantics(
      child: SizedBox.square(
        dimension: size,
        child: DecoratedBox(
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(size * 0.28),
            gradient: const LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [AppColors.emerald400, AppColors.emerald700],
            ),
          ),
          child: const CustomPaint(painter: SpendScopeMarkPainter()),
        ),
      ),
    );
  }
}

/// The white lens-and-trend mark, drawn to fit [Size.shortestSide]. Also used
/// by tool/generate_icons_test.dart to draw the app icons.
class SpendScopeMarkPainter extends CustomPainter {
  const SpendScopeMarkPainter();

  @override
  void paint(Canvas canvas, Size size) {
    final s = size.shortestSide;
    final center = Offset(s * 0.44, s * 0.44);
    final radius = s * 0.22;
    final stroke = Paint()
      ..color = Colors.white
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;

    // Lens.
    canvas.drawCircle(center, radius, stroke..strokeWidth = s * 0.075);

    // Handle, starting at the lens edge and pointing to the bottom right.
    final edge = center + Offset.fromDirection(math.pi / 4, radius);
    canvas.drawLine(
      edge,
      Offset(s * 0.76, s * 0.76),
      stroke..strokeWidth = s * 0.09,
    );

    // Rising trend inside the lens.
    final trend = Path()
      ..moveTo(center.dx - s * 0.12, center.dy + s * 0.05)
      ..lineTo(center.dx - s * 0.03, center.dy - s * 0.02)
      ..lineTo(center.dx + s * 0.03, center.dy + s * 0.03)
      ..lineTo(center.dx + s * 0.11, center.dy - s * 0.08);
    canvas.drawPath(trend, stroke..strokeWidth = s * 0.05);
  }

  @override
  bool shouldRepaint(SpendScopeMarkPainter oldDelegate) => false;
}
