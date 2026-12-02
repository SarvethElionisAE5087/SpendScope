import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/theme/app_colors.dart';

/// Decorative finance illustration for the welcome screen: a spending donut,
/// a rising trend with monthly bars, and small finance icons on a navy card.
///
/// It fills the space it is given; wrap it in an [AspectRatio] to size it.
/// The card is navy in both themes so the brand looks the same everywhere.
class FinanceHeroIllustration extends StatelessWidget {
  const FinanceHeroIllustration({super.key});

  @override
  Widget build(BuildContext context) {
    final isLight = Theme.of(context).brightness == Brightness.light;

    return Semantics(
      image: true,
      label: 'Illustration of spending and savings charts',
      child: ExcludeSemantics(
        child: Container(
          clipBehavior: Clip.antiAlias,
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(28),
            gradient: const LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [AppColors.navy600, AppColors.navy900],
            ),
            border: Border.all(color: Colors.white.withValues(alpha: 0.08)),
            boxShadow: [
              if (isLight)
                BoxShadow(
                  color: AppColors.navy900.withValues(alpha: 0.18),
                  blurRadius: 32,
                  offset: const Offset(0, 16),
                ),
            ],
          ),
          child: LayoutBuilder(
            builder: (context, constraints) {
              final w = constraints.maxWidth;
              final h = constraints.maxHeight;
              final unit = math.min(w, h);
              final badge = unit * 0.15;

              return Stack(
                children: [
                  const Positioned.fill(
                    child: CustomPaint(painter: _HeroChartsPainter()),
                  ),
                  _centeredAt(
                    Offset(w * _donutX, h * _donutY),
                    Icon(
                      Icons.account_balance_wallet_rounded,
                      size: unit * 0.11,
                      color: Colors.white.withValues(alpha: 0.9),
                    ),
                    size: unit * 0.11,
                  ),
                  _centeredAt(
                    Offset(w * 0.11, h * 0.15),
                    const _IconBadge(Icons.savings_rounded),
                    size: badge,
                  ),
                  _centeredAt(
                    Offset(w * 0.47, h * 0.84),
                    const _IconBadge(Icons.receipt_long_rounded),
                    size: badge,
                  ),
                  _centeredAt(
                    Offset(w * 0.9, h * 0.14),
                    const _IconBadge(Icons.shield_outlined),
                    size: badge,
                  ),
                ],
              );
            },
          ),
        ),
      ),
    );
  }

  static Widget _centeredAt(
    Offset center,
    Widget child, {
    required double size,
  }) {
    return Positioned(
      left: center.dx - size / 2,
      top: center.dy - size / 2,
      width: size,
      height: size,
      child: child,
    );
  }
}

// Donut centre as a fraction of the card's width and height.
const double _donutX = 0.29;
const double _donutY = 0.5;

class _IconBadge extends StatelessWidget {
  const _IconBadge(this.icon);

  final IconData icon;

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        return DecoratedBox(
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            color: Colors.white.withValues(alpha: 0.1),
            border: Border.all(color: Colors.white.withValues(alpha: 0.16)),
          ),
          child: Icon(
            icon,
            size: constraints.maxWidth * 0.5,
            color: AppColors.emerald300,
          ),
        );
      },
    );
  }
}

class _HeroChartsPainter extends CustomPainter {
  const _HeroChartsPainter();

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;
    final unit = math.min(w, h);

    _paintGlow(
      canvas,
      Offset(w * 0.88, h * 0.08),
      w * 0.65,
      AppColors.emerald400.withValues(alpha: 0.28),
    );
    _paintGlow(
      canvas,
      Offset(w * 0.05, h),
      w * 0.55,
      AppColors.sky400.withValues(alpha: 0.16),
    );
    _paintDonut(
      canvas,
      Offset(w * _donutX, h * _donutY),
      unit * 0.21,
      unit * 0.075,
    );
    _paintTrendPanel(
      canvas,
      Rect.fromLTRB(w * 0.54, h * 0.2, w * 0.92, h * 0.8),
      unit,
    );
  }

  void _paintGlow(Canvas canvas, Offset center, double radius, Color color) {
    final paint = Paint()
      ..shader = RadialGradient(colors: [color, color.withValues(alpha: 0)])
          .createShader(Rect.fromCircle(center: center, radius: radius));
    canvas.drawCircle(center, radius, paint);
  }

  void _paintDonut(
    Canvas canvas,
    Offset center,
    double radius,
    double strokeWidth,
  ) {
    final track = Paint()
      ..color = Colors.white.withValues(alpha: 0.06)
      ..style = PaintingStyle.stroke
      ..strokeWidth = strokeWidth;
    canvas.drawCircle(center, radius, track);

    const segments = [
      (0.38, AppColors.emerald400),
      (0.24, AppColors.teal400),
      (0.20, AppColors.sky400),
      (0.18, AppColors.grey300),
    ];
    const gap = 0.06;
    final rect = Rect.fromCircle(center: center, radius: radius);
    var start = -math.pi / 2;
    for (final (fraction, color) in segments) {
      final sweep = fraction * 2 * math.pi;
      final paint = Paint()
        ..color = color
        ..style = PaintingStyle.stroke
        ..strokeWidth = strokeWidth;
      canvas.drawArc(rect, start + gap / 2, sweep - gap, false, paint);
      start += sweep;
    }
  }

  void _paintTrendPanel(Canvas canvas, Rect panel, double unit) {
    final panelShape = RRect.fromRectAndRadius(
      panel,
      Radius.circular(unit * 0.06),
    );
    canvas.drawRRect(
      panelShape,
      Paint()..color = Colors.white.withValues(alpha: 0.07),
    );
    canvas.drawRRect(
      panelShape,
      Paint()
        ..color = Colors.white.withValues(alpha: 0.12)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1,
    );

    final padding = unit * 0.05;
    final chart = Rect.fromLTRB(
      panel.left + padding,
      panel.top + padding,
      panel.right - padding,
      panel.top + panel.height * 0.58,
    );

    // Rising trend, as fractions of the chart height from the bottom.
    const values = [0.30, 0.42, 0.36, 0.55, 0.50, 0.70, 0.82];
    final points = [
      for (var i = 0; i < values.length; i++)
        Offset(
          chart.left + chart.width * i / (values.length - 1),
          chart.bottom - chart.height * values[i],
        ),
    ];
    final line = Path()..moveTo(points.first.dx, points.first.dy);
    for (var i = 1; i < points.length; i++) {
      final previous = points[i - 1];
      final current = points[i];
      final midX = (previous.dx + current.dx) / 2;
      line.cubicTo(midX, previous.dy, midX, current.dy, current.dx, current.dy);
    }

    final area = Path.from(line)
      ..lineTo(points.last.dx, chart.bottom)
      ..lineTo(points.first.dx, chart.bottom)
      ..close();
    canvas.drawPath(
      area,
      Paint()
        ..shader = LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [
            AppColors.emerald400.withValues(alpha: 0.35),
            AppColors.emerald400.withValues(alpha: 0),
          ],
        ).createShader(chart),
    );
    canvas.drawPath(
      line,
      Paint()
        ..color = AppColors.emerald400
        ..style = PaintingStyle.stroke
        ..strokeWidth = math.max(2, unit * 0.016)
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round,
    );

    final latest = points.last;
    canvas.drawCircle(
      latest,
      unit * 0.045,
      Paint()..color = AppColors.emerald400.withValues(alpha: 0.25),
    );
    canvas.drawCircle(latest, unit * 0.022, Paint()..color = Colors.white);

    // Monthly bars below the trend; the latest month is highlighted.
    final bars = Rect.fromLTRB(
      chart.left,
      panel.top + panel.height * 0.68,
      chart.right,
      panel.bottom - padding,
    );
    const heights = [0.45, 0.70, 0.55, 0.90, 0.65];
    final slot = bars.width / heights.length;
    final barWidth = slot * 0.5;
    for (var i = 0; i < heights.length; i++) {
      final left = bars.left + slot * i + (slot - barWidth) / 2;
      final isLatest = i == heights.length - 1;
      canvas.drawRRect(
        RRect.fromLTRBR(
          left,
          bars.bottom - bars.height * heights[i],
          left + barWidth,
          bars.bottom,
          Radius.circular(barWidth / 2),
        ),
        Paint()
          ..color = isLatest
              ? AppColors.emerald400
              : Colors.white.withValues(alpha: 0.22),
      );
    }
  }

  @override
  bool shouldRepaint(_HeroChartsPainter oldDelegate) => false;
}
