import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/core/constants/brand.dart';
import 'package:spendscope_app/core/widgets/form_page.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';

enum _AccountAction { changePassword, logOut }

/// Where a signed-in, onboarded user lands. A placeholder until the dashboard
/// is built (M2); it already offers the account actions.
class DashboardScreen extends ConsumerWidget {
  const DashboardScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final session = ref.watch(sessionControllerProvider);
    final name = session is SignedIn ? session.user.displayName : '';
    final theme = Theme.of(context);

    return FormPage(
      title: Brand.name,
      actions: [
        PopupMenuButton<_AccountAction>(
          tooltip: 'Account',
          icon: const Icon(Icons.account_circle_outlined),
          onSelected: (action) => switch (action) {
            _AccountAction.changePassword => context.go(
              AppRoutes.changePassword,
            ),
            _AccountAction.logOut =>
              ref.read(sessionControllerProvider.notifier).logOut(),
          },
          itemBuilder: (context) => const [
            PopupMenuItem(
              value: _AccountAction.changePassword,
              child: Text('Change password'),
            ),
            PopupMenuItem(value: _AccountAction.logOut, child: Text('Log out')),
          ],
        ),
      ],
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Icon(
            Icons.insights_rounded,
            size: 48,
            color: theme.colorScheme.primary,
          ),
          const SizedBox(height: 16),
          FormHeading(
            heading: 'Hi, $name',
            message:
                "You're all set up. Adding expenses, budgets and goals is "
                'coming in an upcoming SpendScope release.',
          ),
        ],
      ),
    );
  }
}
