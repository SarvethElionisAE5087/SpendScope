import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/core/layout/app_layout.dart';

/// Navigation between the signed-in sections: a bottom navigation bar on
/// narrow windows (phones) and a navigation rail on wider ones, chosen by
/// width rather than platform (docs/ARCHITECTURE.md §3.3).
class HomeShell extends StatelessWidget {
  const HomeShell({super.key, required this.location, required this.child});

  final String location;
  final Widget child;

  static const List<
    ({String route, String label, IconData icon, IconData selected})
  >
  _sections = [
    (
      route: AppRoutes.transactions,
      label: 'Transactions',
      icon: Icons.receipt_long_outlined,
      selected: Icons.receipt_long,
    ),
    (
      route: AppRoutes.categories,
      label: 'Categories',
      icon: Icons.category_outlined,
      selected: Icons.category,
    ),
    (
      route: AppRoutes.incomeSources,
      label: 'Income',
      icon: Icons.payments_outlined,
      selected: Icons.payments,
    ),
  ];

  int get _index {
    final index = _sections.indexWhere((s) => location.startsWith(s.route));
    return index < 0 ? 0 : index;
  }

  @override
  Widget build(BuildContext context) {
    void go(int index) => context.go(_sections[index].route);
    final compact =
        MediaQuery.sizeOf(context).width < AppLayout.compactMaxWidth;

    if (compact) {
      return Scaffold(
        body: child,
        bottomNavigationBar: NavigationBar(
          selectedIndex: _index,
          onDestinationSelected: go,
          destinations: [
            for (final s in _sections)
              NavigationDestination(
                icon: Icon(s.icon),
                selectedIcon: Icon(s.selected),
                label: s.label,
              ),
          ],
        ),
      );
    }
    return Scaffold(
      body: Row(
        children: [
          SafeArea(
            child: NavigationRail(
              selectedIndex: _index,
              onDestinationSelected: go,
              labelType: NavigationRailLabelType.all,
              destinations: [
                for (final s in _sections)
                  NavigationRailDestination(
                    icon: Icon(s.icon),
                    selectedIcon: Icon(s.selected),
                    label: Text(s.label),
                  ),
              ],
            ),
          ),
          const VerticalDivider(width: 1),
          Expanded(child: child),
        ],
      ),
    );
  }
}
