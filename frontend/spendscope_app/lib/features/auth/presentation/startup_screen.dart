import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/layout/app_layout.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';

/// Shown at start-up while the saved session is checked, and if that check
/// fails (for example without a connection).
class StartupScreen extends ConsumerWidget {
  const StartupScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final session = ref.watch(sessionControllerProvider);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: switch (session) {
            SessionRestoreFailed(:final message) => _RestoreFailed(message),
            _ => const CircularProgressIndicator(
              semanticsLabel: 'Loading SpendScope',
            ),
          },
        ),
      ),
    );
  }
}

class _RestoreFailed extends ConsumerWidget {
  const _RestoreFailed(this.message);

  final String message;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final controller = ref.read(sessionControllerProvider.notifier);
    return SingleChildScrollView(
      padding: const EdgeInsets.all(24),
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: AppLayout.panelMaxWidth),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Icon(
              Icons.cloud_off_rounded,
              size: 48,
              color: theme.colorScheme.primary,
            ),
            const SizedBox(height: 16),
            Semantics(
              header: true,
              child: Text(
                "Can't connect right now",
                textAlign: TextAlign.center,
                style: theme.textTheme.headlineSmall,
              ),
            ),
            const SizedBox(height: 8),
            Text(
              message,
              textAlign: TextAlign.center,
              style: theme.textTheme.bodyMedium?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(height: 24),
            FilledButton(
              onPressed: controller.retryRestore,
              child: const Text('Try again'),
            ),
            const SizedBox(height: 8),
            TextButton(
              onPressed: controller.logOut,
              child: const Text('Log out on this device'),
            ),
          ],
        ),
      ),
    );
  }
}
