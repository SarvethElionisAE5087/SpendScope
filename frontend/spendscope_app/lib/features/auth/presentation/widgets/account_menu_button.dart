import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';

enum _AccountAction { changePassword, logOut }

/// The account menu in the app bar of every signed-in screen.
class AccountMenuButton extends ConsumerWidget {
  const AccountMenuButton({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return PopupMenuButton<_AccountAction>(
      tooltip: 'Account',
      icon: const Icon(Icons.account_circle_outlined),
      onSelected: (action) => switch (action) {
        _AccountAction.changePassword => context.go(AppRoutes.changePassword),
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
    );
  }
}
