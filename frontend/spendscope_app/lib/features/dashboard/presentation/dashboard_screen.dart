import 'package:fl_chart/fl_chart.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/core/formatting/months.dart';
import 'package:spendscope_app/core/layout/app_layout.dart';
import 'package:spendscope_app/core/money/money.dart';
import 'package:spendscope_app/core/network/api_exception.dart';
import 'package:spendscope_app/core/widgets/category_avatar.dart';
import 'package:spendscope_app/core/widgets/error_banner.dart';
import 'package:spendscope_app/core/widgets/month_switcher.dart';
import 'package:spendscope_app/core/widgets/status_progress.dart';
import 'package:spendscope_app/features/auth/presentation/widgets/account_menu_button.dart';
import 'package:spendscope_app/features/dashboard/data/analytics_api.dart';
import 'package:spendscope_app/features/profile/presentation/current_profile.dart';

/// The month at a glance (T-305): totals, spending by category, a six-month
/// trend, budgets, goals and recent transactions.
///
/// Charts are drawn from the API's decimal strings converted to `double`,
/// for drawing only; every amount shown as text comes from `Money`.
class DashboardScreen extends ConsumerStatefulWidget {
  const DashboardScreen({super.key});

  @override
  ConsumerState<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends ConsumerState<DashboardScreen> {
  String _month = Months.current();

  Future<void> _refresh() async {
    ref
      ..invalidate(dashboardProvider(_month))
      ..invalidate(trendProvider);
    await ref.read(dashboardProvider(_month).future);
  }

  @override
  Widget build(BuildContext context) {
    final wide = MediaQuery.sizeOf(context).width >= AppLayout.compactMaxWidth;
    final dashboard = ref.watch(dashboardProvider(_month));
    final locale = ref.watch(currentProfileProvider).value?.locale ?? 'en-IN';

    return Scaffold(
      appBar: AppBar(
        title: const Text('Home'),
        actions: const [AccountMenuButton()],
      ),
      floatingActionButton: wide
          ? null
          : FloatingActionButton(
              tooltip: 'Add transaction',
              onPressed: () => context.go(AppRoutes.newTransaction),
              child: const Icon(Icons.add),
            ),
      body: RefreshIndicator(
        onRefresh: _refresh,
        child: Align(
          alignment: Alignment.topCenter,
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 720),
            child: ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.fromLTRB(16, 0, 16, 88),
              children: [
                MonthSwitcher(
                  month: _month,
                  onChanged: (month) => setState(() => _month = month),
                ),
                ...switch (dashboard) {
                  AsyncData(:final value) => _content(context, value, locale),
                  AsyncError(:final error) => [
                    ErrorBanner(
                      message: error is ApiException
                          ? error.message
                          : 'The dashboard could not be loaded.',
                    ),
                  ],
                  _ => [
                    const Padding(
                      padding: EdgeInsets.all(32),
                      child: Center(child: CircularProgressIndicator()),
                    ),
                  ],
                },
              ],
            ),
          ),
        ),
      ),
    );
  }

  List<Widget> _content(
    BuildContext context,
    DashboardData data,
    String locale,
  ) {
    String money(String amount, {bool signed = false}) => Money.fromApi(
      amount,
      data.currency,
    ).format(locale: locale, signed: signed);

    return [
      _Totals(
        income: money(data.income),
        expense: money(data.expense),
        net: money(data.net),
        savingsRate: data.savingsRate == null ? '–' : '${data.savingsRate}%',
      ),
      if (data.isEmpty)
        _Card(
          title: 'Get started',
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Text(
                'Add your first expense to see where your money goes.',
              ),
              const SizedBox(height: 12),
              FilledButton.icon(
                onPressed: () => context.go(AppRoutes.newTransaction),
                icon: const Icon(Icons.add),
                label: const Text('Add your first expense'),
              ),
            ],
          ),
        ),
      if (data.byCategory.isNotEmpty)
        _Card(
          title: 'Spending by category',
          child: _CategoryChart(items: data.byCategory, money: money),
        ),
      const _Card(title: 'Last 6 months', child: _TrendChart()),
      _Card(
        title: 'Budgets this month',
        action: TextButton(
          onPressed: () => context.go(AppRoutes.budgets),
          child: const Text('View budgets'),
        ),
        child: Text(
          data.budgetsOnTrack + data.budgetsWarning + data.budgetsExceeded == 0
              ? 'No budgets for this month yet.'
              : '${data.budgetsOnTrack} on track · ${data.budgetsWarning} near '
                    'the limit · ${data.budgetsExceeded} over budget',
        ),
      ),
      if (data.goals.isNotEmpty)
        _Card(
          title: 'Savings goals',
          action: TextButton(
            onPressed: () => context.go(AppRoutes.goals),
            child: const Text('View goals'),
          ),
          child: Column(
            children: [
              for (final goal in data.goals)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Text(
                        '${goal.name}: ${money(goal.saved)} of '
                        '${money(goal.target)}',
                      ),
                      const SizedBox(height: 6),
                      StatusProgress(
                        percent: goal.percent,
                        status: goal.status,
                      ),
                    ],
                  ),
                ),
            ],
          ),
        ),
      if (data.recent.isNotEmpty)
        _Card(
          title: 'Recent transactions',
          action: TextButton(
            onPressed: () => context.go(AppRoutes.transactions),
            child: const Text('See all'),
          ),
          child: Column(
            children: [
              for (final t in data.recent)
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: Text(t.merchant ?? t.categoryName ?? 'Income'),
                  subtitle: Text(Dates.dayHeading(t.occurredOn)),
                  trailing: Text(
                    t.type == 'income'
                        ? money(t.amount, signed: true)
                        : '−${money(t.amount)}',
                  ),
                ),
            ],
          ),
        ),
    ];
  }
}

class _Totals extends StatelessWidget {
  const _Totals({
    required this.income,
    required this.expense,
    required this.net,
    required this.savingsRate,
  });

  final String income;
  final String expense;
  final String net;
  final String savingsRate;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    Widget tile(String label, String value) => SizedBox(
      width: 160,
      child: Card(
        margin: EdgeInsets.zero,
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(label, style: theme.textTheme.labelLarge),
              const SizedBox(height: 4),
              FittedBox(
                fit: BoxFit.scaleDown,
                alignment: Alignment.centerLeft,
                child: Text(value, style: theme.textTheme.titleMedium),
              ),
            ],
          ),
        ),
      ),
    );
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Wrap(
        spacing: 8,
        runSpacing: 8,
        alignment: WrapAlignment.center,
        children: [
          tile('Income', income),
          tile('Expenses', expense),
          tile('Net', net),
          tile('Savings rate', savingsRate),
        ],
      ),
    );
  }
}

class _Card extends StatelessWidget {
  const _Card({required this.title, required this.child, this.action});

  final String title;
  final Widget child;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    return Card(
      margin: const EdgeInsets.only(top: 12),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Expanded(
                  child: Semantics(
                    header: true,
                    child: Text(
                      title,
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                  ),
                ),
                ?action,
              ],
            ),
            const SizedBox(height: 12),
            child,
          ],
        ),
      ),
    );
  }
}

/// Fallback colours for categories without one.
const List<String> _palette = [
  '#1E88E5',
  '#F4511E',
  '#4CAF50',
  '#8E24AA',
  '#00ACC1',
  '#F9A825',
];

class _CategoryChart extends StatelessWidget {
  const _CategoryChart({required this.items, required this.money});

  final List<CategorySpend> items;
  final String Function(String amount) money;

  Color _color(int index, CategorySpend item) =>
      colorFromHex(item.color) ??
      colorFromHex(_palette[index % _palette.length])!;

  @override
  Widget build(BuildContext context) {
    final summary = items
        .map((i) => '${i.name} ${money(i.amount)}, ${i.percent} percent')
        .join('; ');
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          container: true,
          label: 'Spending by category: $summary',
          excludeSemantics: true,
          child: SizedBox(
            height: 180,
            child: PieChart(
              PieChartData(
                centerSpaceRadius: 48,
                sectionsSpace: 2,
                sections: [
                  for (final (index, item) in items.indexed)
                    PieChartSectionData(
                      value: double.parse(item.amount),
                      color: _color(index, item),
                      radius: 36,
                      showTitle: false,
                    ),
                ],
              ),
            ),
          ),
        ),
        const SizedBox(height: 12),
        for (final (index, item) in items.indexed)
          ListTile(
            contentPadding: EdgeInsets.zero,
            dense: true,
            leading: CategoryAvatar(
              icon: item.icon,
              color: item.color ?? _palette[index % _palette.length],
              size: 32,
            ),
            title: Text(item.name),
            subtitle: Text('${item.percent}%'),
            trailing: Text(money(item.amount)),
          ),
      ],
    );
  }
}

class _TrendChart extends ConsumerWidget {
  const _TrendChart();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final scheme = Theme.of(context).colorScheme;
    final trend = ref.watch(trendProvider);
    return switch (trend) {
      AsyncData(:final value) => _chart(context, value, scheme),
      AsyncError() => const Text('The trend could not be loaded.'),
      _ => const SizedBox(
        height: 180,
        child: Center(child: CircularProgressIndicator()),
      ),
    };
  }

  Widget _chart(
    BuildContext context,
    List<TrendMonth> months,
    ColorScheme scheme,
  ) {
    final summary = months
        .map(
          (m) =>
              '${Months.label(m.month)}: income ${m.income}, expenses ${m.expense}',
        )
        .join('; ');
    Widget key(Color color, String label) => Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(width: 12, height: 12, color: color),
        const SizedBox(width: 6),
        Text(label),
      ],
    );
    return Column(
      children: [
        Semantics(
          container: true,
          label: 'Income and expenses by month: $summary',
          excludeSemantics: true,
          child: SizedBox(
            height: 180,
            child: BarChart(
              BarChartData(
                barTouchData: BarTouchData(enabled: false),
                gridData: const FlGridData(show: false),
                borderData: FlBorderData(show: false),
                titlesData: FlTitlesData(
                  leftTitles: const AxisTitles(),
                  rightTitles: const AxisTitles(),
                  topTitles: const AxisTitles(),
                  bottomTitles: AxisTitles(
                    sideTitles: SideTitles(
                      showTitles: true,
                      getTitlesWidget: (value, meta) => Padding(
                        padding: const EdgeInsets.only(top: 4),
                        child: Text(Months.short(months[value.toInt()].month)),
                      ),
                    ),
                  ),
                ),
                barGroups: [
                  for (final (index, m) in months.indexed)
                    BarChartGroupData(
                      x: index,
                      barRods: [
                        BarChartRodData(
                          toY: double.parse(m.income),
                          color: scheme.primary,
                          width: 8,
                        ),
                        BarChartRodData(
                          toY: double.parse(m.expense),
                          color: scheme.tertiary,
                          width: 8,
                        ),
                      ],
                    ),
                ],
              ),
            ),
          ),
        ),
        const SizedBox(height: 8),
        Wrap(
          spacing: 16,
          children: [
            key(scheme.primary, 'Income'),
            key(scheme.tertiary, 'Expenses'),
          ],
        ),
      ],
    );
  }
}
