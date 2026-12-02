import 'dart:math' as math;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/app/theme/theme_mode_controller.dart';
import 'package:spendscope_app/core/constants/brand.dart';
import 'package:spendscope_app/core/layout/app_layout.dart';
import 'package:spendscope_app/core/widgets/spendscope_logo.dart';
import 'package:spendscope_app/features/welcome/presentation/widgets/finance_hero_illustration.dart';

/// First screen of the app. Leads to registration or login.
class WelcomeScreen extends StatelessWidget {
  const WelcomeScreen({super.key});

  static const double _verticalPadding = 16;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) {
            final width = constraints.maxWidth;
            final isExpanded = width >= AppLayout.expandedMinWidth;
            final maxContentWidth = isExpanded
                ? AppLayout.wideMaxWidth
                : AppLayout.singleColumnMaxWidth;
            final contentWidth = math.max(
              0.0,
              math.min(
                width - AppLayout.horizontalPadding(width) * 2,
                maxContentWidth,
              ),
            );

            // Scrolls on short windows and with large text; otherwise the
            // footer sits at the bottom of the window. The minimum width
            // keeps the content centred: the Scaffold body's constraints are
            // loose, so the column would otherwise shrink and sit at the left.
            return SingleChildScrollView(
              padding: const EdgeInsets.symmetric(vertical: _verticalPadding),
              child: ConstrainedBox(
                constraints: BoxConstraints(
                  minWidth: width,
                  minHeight: math.max(
                    0.0,
                    constraints.maxHeight - _verticalPadding * 2,
                  ),
                ),
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    SizedBox(width: contentWidth, child: const _Header()),
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 32),
                      child: SizedBox(
                        width: contentWidth,
                        child: isExpanded
                            ? const _ExpandedBody()
                            : const _CompactBody(),
                      ),
                    ),
                    SizedBox(width: contentWidth, child: const _Footer()),
                  ],
                ),
              ),
            );
          },
        ),
      ),
    );
  }
}

class _Header extends ConsumerWidget {
  const _Header();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final brightness = Theme.of(context).brightness;
    final isDark = brightness == Brightness.dark;

    return Row(
      children: [
        const Expanded(
          child: Align(
            alignment: AlignmentDirectional.centerStart,
            child: SpendScopeLogo(),
          ),
        ),
        IconButton(
          tooltip: isDark ? 'Switch to light theme' : 'Switch to dark theme',
          onPressed: () =>
              ref.read(themeModeProvider.notifier).toggle(brightness),
          icon: Icon(
            isDark ? Icons.light_mode_outlined : Icons.dark_mode_outlined,
          ),
        ),
      ],
    );
  }
}

/// Phones and narrow windows: illustration above the message.
class _CompactBody extends StatelessWidget {
  const _CompactBody();

  @override
  Widget build(BuildContext context) {
    return const Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        AspectRatio(aspectRatio: 3 / 2, child: FinanceHeroIllustration()),
        SizedBox(height: 32),
        _Message(isLarge: false),
        SizedBox(height: 32),
        _Actions(),
      ],
    );
  }
}

/// Wide windows: illustration beside the message.
class _ExpandedBody extends StatelessWidget {
  const _ExpandedBody();

  @override
  Widget build(BuildContext context) {
    return const Row(
      children: [
        Expanded(
          flex: 11,
          child: AspectRatio(
            aspectRatio: 1.1,
            child: FinanceHeroIllustration(),
          ),
        ),
        SizedBox(width: 56),
        Expanded(
          flex: 9,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              _Message(isLarge: true),
              SizedBox(height: 40),
              _Actions(),
            ],
          ),
        ),
      ],
    );
  }
}

class _Message extends StatelessWidget {
  const _Message({required this.isLarge});

  final bool isLarge;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final headingStyle = isLarge
        ? theme.textTheme.displaySmall
        : theme.textTheme.headlineMedium;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        DecoratedBox(
          decoration: BoxDecoration(
            color: scheme.primaryContainer,
            borderRadius: BorderRadius.circular(999),
          ),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
            child: Text(
              Brand.tagline,
              style: theme.textTheme.labelLarge?.copyWith(
                color: scheme.onPrimaryContainer,
              ),
            ),
          ),
        ),
        const SizedBox(height: 20),
        Semantics(
          header: true,
          child: Text(
            'Take control of your money.',
            style: headingStyle?.copyWith(color: scheme.onSurface),
          ),
        ),
        const SizedBox(height: 16),
        Text(
          'Track expenses, manage budgets and understand your financial habits '
          'with your personal finance companion.',
          style: theme.textTheme.bodyLarge?.copyWith(
            color: scheme.onSurfaceVariant,
            height: 1.5,
          ),
        ),
      ],
    );
  }
}

class _Actions extends StatelessWidget {
  const _Actions();

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        FilledButton(
          onPressed: () => context.go(AppRoutes.register),
          child: const Text('Get Started'),
        ),
        const SizedBox(height: 12),
        OutlinedButton(
          onPressed: () => context.go(AppRoutes.login),
          child: const Text('Log in'),
        ),
      ],
    );
  }
}

class _Footer extends StatelessWidget {
  const _Footer();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;

    return Column(
      children: [
        const Divider(),
        const SizedBox(height: 20),
        Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(Icons.lock_outline_rounded, size: 18, color: scheme.primary),
            const SizedBox(width: 8),
            Flexible(
              child: Text(
                'Private by design',
                style: theme.textTheme.labelLarge?.copyWith(
                  color: scheme.onSurface,
                ),
              ),
            ),
          ],
        ),
        const SizedBox(height: 6),
        // Two deliberate lines, so a single word never wraps on its own.
        Text(
          'SpendScope helps you understand your money.\nIt never moves it.',
          textAlign: TextAlign.center,
          style: theme.textTheme.bodySmall?.copyWith(
            color: scheme.onSurfaceVariant,
          ),
        ),
      ],
    );
  }
}
