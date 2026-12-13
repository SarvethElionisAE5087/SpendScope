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
    ({
      String route,
      String label,
      IconData icon,
      IconData selected,
      List<String> also,
    })
  >
  _sections = [
    (
      route: AppRoutes.dashboard,
      label: 'Home',
      icon: Icons.home_outlined,
      selected: Icons.home,
      also: [],
    ),
    (
      route: AppRoutes.transactions,
      label: 'Transactions',
      icon: Icons.receipt_long_outlined,
      selected: Icons.receipt_long,
      also: [],
    ),
    (
      route: AppRoutes.budgets,
      label: 'Budgets',
      icon: Icons.account_balance_wallet_outlined,
      selected: Icons.account_balance_wallet,
      also: [],
    ),
    (
      route: AppRoutes.goals,
      label: 'Goals',
      icon: Icons.savings_outlined,
      selected: Icons.savings,
      also: [],
    ),
    (
      route: AppRoutes.more,
      label: 'More',
      icon: Icons.more_horiz,
      selected: Icons.more_horiz,
      also: [
        AppRoutes.categories,
        AppRoutes.incomeSources,
        AppRoutes.assistant,
      ],
    ),
  ];

  int get _index {
    final index = _sections.indexWhere(
      (s) => [s.route, ...s.also].any(location.startsWith),
    );
    return index < 0 ? 0 : index;
  }

  @override
  Widget build(BuildContext context) {
    void go(int index) => context.go(_sections[index].route);
    final compact =
        MediaQuery.sizeOf(context).width < AppLayout.compactMaxWidth;

    if (compact) {
      // Deliberately not a Scaffold: the section's own Scaffold is then the
      // one that shows SnackBars, and it lifts its + button above them. With
      // a Scaffold here as well, SnackBars appeared on this outer one and
      // briefly covered the + button.
      return Column(
        children: [
          Expanded(
            // The navigation bar below takes the bottom system inset.
            child: MediaQuery.removePadding(
              context: context,
              removeBottom: true,
              child: child,
            ),
          ),
          NavigationBar(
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
        ],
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
