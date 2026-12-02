import 'dart:math' as math;

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/theme/app_theme.dart';
import 'package:spendscope_app/core/theme/app_colors.dart';

/// WCAG 2 contrast ratio between two opaque colours (1 to 21).
double contrastRatio(Color a, Color b) {
  final la = a.computeLuminance();
  final lb = b.computeLuminance();
  return (math.max(la, lb) + 0.05) / (math.min(la, lb) + 0.05);
}

void main() {
  final themes = {'light': AppTheme.light, 'dark': AppTheme.dark};

  themes.forEach((name, theme) {
    group('$name theme', () {
      final scheme = theme.colorScheme;

      test('text and background pairs meet WCAG AA contrast (4.5:1)', () {
        final pairs = {
          'onPrimary on primary': (scheme.onPrimary, scheme.primary),
          'onPrimaryContainer on primaryContainer': (
            scheme.onPrimaryContainer,
            scheme.primaryContainer,
          ),
          'onSecondaryContainer on secondaryContainer': (
            scheme.onSecondaryContainer,
            scheme.secondaryContainer,
          ),
          'onSurface on surface': (scheme.onSurface, scheme.surface),
          'onSurfaceVariant on surface': (
            scheme.onSurfaceVariant,
            scheme.surface,
          ),
        };

        pairs.forEach((label, colors) {
          final (foreground, background) = colors;
          expect(
            contrastRatio(foreground, background),
            greaterThanOrEqualTo(4.5),
            reason: label,
          );
        });
      });

      test('tonal buttons use the navy brand tint, not a seed colour', () {
        expect(
          scheme.secondaryContainer,
          anyOf(AppColors.navy100, AppColors.navy600),
        );
      });
    });
  });
}
