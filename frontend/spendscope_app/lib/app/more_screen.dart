import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/features/auth/presentation/widgets/account_menu_button.dart';

/// The fifth section: management screens that do not need their own tab.
class MoreScreen extends StatelessWidget {
  const MoreScreen({super.key});

  @override
  Widget build(BuildContext context) {
    Widget item(IconData icon, String label, String route) => ListTile(
      leading: Icon(icon),
      title: Text(label),
      trailing: const Icon(Icons.chevron_right),
      onTap: () => context.go(route),
    );
    return Scaffold(
      appBar: AppBar(
        title: const Text('More'),
        actions: const [AccountMenuButton()],
      ),
      body: ListView(
        children: [
          item(Icons.category_outlined, 'Categories', AppRoutes.categories),
          item(
            Icons.payments_outlined,
            'Income sources',
            AppRoutes.incomeSources,
          ),
        ],
      ),
    );
  }
}
