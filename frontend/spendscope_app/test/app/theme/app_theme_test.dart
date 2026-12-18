import 'dart:io';
import 'dart:math' as math;

import 'package:flutter/foundation.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/theme/app_theme.dart';
import 'package:spendscope_app/core/theme/app_colors.dart';
import 'package:spendscope_app/main.dart';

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

      test('text is Inter with tabular figures in every style', () {
        final text = theme.textTheme;
        final styles = {
          'displayLarge': text.displayLarge,
          'headlineMedium': text.headlineMedium,
          'titleLarge': text.titleLarge,
          'titleMedium': text.titleMedium,
          'bodyLarge': text.bodyLarge,
          'bodyMedium': text.bodyMedium,
          'bodySmall': text.bodySmall,
          'labelLarge': text.labelLarge,
          'labelSmall': text.labelSmall,
        };
        styles.forEach((name, style) {
          expect(style?.fontFamily, AppTheme.fontFamily, reason: name);
          expect(
            style?.fontFeatures,
            contains(const FontFeature.tabularFigures()),
            reason: name,
          );
        });
      });

      test("a text field's line stands out from its fill (3:1)", () {
        final fields = theme.inputDecorationTheme;
        final fill = fields.fillColor!;
        for (final border in [fields.enabledBorder, fields.focusedBorder]) {
          expect(
            contrastRatio(border!.borderSide.color, fill),
            greaterThanOrEqualTo(3),
          );
        }
      });

      test('navigation labels meet 4.5:1 on the bar', () {
        final bar = theme.navigationBarTheme;
        for (final selected in [true, false]) {
          final label = bar.labelTextStyle!.resolve({
            if (selected) WidgetState.selected,
          });
          expect(
            contrastRatio(label!.color!, bar.backgroundColor!),
            greaterThanOrEqualTo(4.5),
          );
        }
      });

      test("the add button's icon meets 4.5:1", () {
        final button = theme.floatingActionButtonTheme;
        expect(
          contrastRatio(button.foregroundColor!, button.backgroundColor!),
          greaterThanOrEqualTo(4.5),
        );
      });
    });
  });

  group('the bundled font', () {
    test("Inter's four weights and its licence are in the app", () {
      for (final name in [
        'Inter-Regular.ttf',
        'Inter-Medium.ttf',
        'Inter-SemiBold.ttf',
        'Inter-Bold.ttf',
        'Inter-OFL.txt',
      ]) {
        expect(File('assets/fonts/$name').existsSync(), isTrue, reason: name);
      }
      final pubspec = File('pubspec.yaml').readAsStringSync();
      expect(pubspec, contains('family: Inter'));
      for (final weight in [500, 600, 700]) {
        expect(pubspec, contains('weight: $weight'));
      }
    });

    test('no font comes from the network', () {
      // google_fonts downloads fonts from Google's servers while the app runs,
      // which would send users' IP addresses to Google (SECURITY.md, D-10).
      final pubspec = File('pubspec.yaml').readAsStringSync();
      expect(pubspec, isNot(contains('google_fonts')));
    });

    testWidgets("its licence is listed with the app's other licences", (
      tester,
    ) async {
      registerFontLicence();

      final entries = await tester.runAsync(
        () => LicenseRegistry.licenses.toList(),
      );

      final inter = entries!.where((entry) => entry.packages.contains('Inter'));
      expect(inter, isNotEmpty);
      expect(
        inter.first.paragraphs.map((p) => p.text).join(' '),
        contains('SIL Open Font License'),
      );
    });
  });
}
