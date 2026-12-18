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
import 'package:spendscope_app/core/theme/app_colors.dart';
import 'package:spendscope_app/core/theme/app_spacing.dart';
import 'package:spendscope_app/core/widgets/amount_tile.dart';
import 'package:spendscope_app/core/widgets/category_avatar.dart';
import 'package:spendscope_app/core/widgets/empty_state.dart';
import 'package:spendscope_app/core/widgets/error_banner.dart';
import 'package:spendscope_app/core/widgets/hero_card.dart';
import 'package:spendscope_app/core/widgets/month_switcher.dart';
import 'package:spendscope_app/core/widgets/responsive.dart';
import 'package:spendscope_app/core/widgets/reveal.dart';
import 'package:spendscope_app/core/widgets/section_card.dart';
import 'package:spendscope_app/core/widgets/stat_card.dart';
import 'package:spendscope_app/core/widgets/status_progress.dart';
import 'package:spendscope_app/features/auth/presentation/widgets/account_menu_button.dart';
import 'package:spendscope_app/features/categories/data/categories_api.dart';
import 'package:spendscope_app/features/dashboard/data/analytics_api.dart';
import 'package:spendscope_app/features/profile/presentation/current_profile.dart';

/// The month at a glance (T-305; app UI revamp): this month's net balance on a
/// hero card, income and spending with how they changed, the top categories,
/// a six-month trend, budgets, goals and recent transactions. Two columns of
/// cards on a wide window, one on a phone.
///
/// Charts and bars are drawn from the API's decimal strings converted to
/// `double`, for drawing only; every amount shown as text comes from `Money`.
class DashboardScreen extends ConsumerStatefulWidget {
  const DashboardScreen({super.key});

  /// The top categories shown; the rest are counted.
  static const int maxCategories = 6;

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
            constraints: const BoxConstraints(
              maxWidth: AppLayout.contentMaxWidth,
            ),
            child: ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.fromLTRB(
                AppSpacing.lg,
                0,
                AppSpacing.lg,
                88,
              ),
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
                      padding: EdgeInsets.all(AppSpacing.xxl),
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
    final trend = ref.watch(trendProvider).value;
    final categories = ref.watch(categoriesProvider).value ?? const [];

    final summary = _Summary(
      net: money(data.net),
      income: money(data.income),
      expense: money(data.expense),
      savingsRate: data.savingsRate == null ? '–' : '${data.savingsRate}%',
      trend: _Change.of(trend, data),
    );
    final trendCard = const SectionCard(
      title: 'Last 6 months',
      icon: Icons.bar_chart_rounded,
      child: _TrendChart(),
    );
    final budgets = _budgetsCard(context, data);

    if (data.isEmpty) {
      return [
        Reveal(child: summary),
        const SizedBox(height: AppSpacing.lg),
        Reveal(
          order: 1,
          child: Card(
            child: EmptyState(
              icon: Icons.rocket_launch_outlined,
              title: 'Get started',
              message: 'Add your first expense to see where your money goes.',
              actionLabel: 'Add your first expense',
              onAction: () => context.go(AppRoutes.newTransaction),
            ),
          ),
        ),
        const SizedBox(height: AppSpacing.lg),
        TwoColumns(
          left: [Reveal(order: 2, child: trendCard)],
          right: [Reveal(order: 3, child: budgets)],
        ),
      ];
    }

    return [
      Reveal(child: summary),
      const SizedBox(height: AppSpacing.lg),
      TwoColumns(
        left: [
          if (data.byCategory.isNotEmpty)
            Reveal(
              order: 1,
              child: SectionCard(
                title: 'Top categories',
                icon: Icons.donut_small_outlined,
                child: _CategoryBreakdown(items: data.byCategory, money: money),
              ),
            ),
          Reveal(order: 2, child: trendCard),
        ],
        right: [
          Reveal(order: 3, child: budgets),
          if (data.goals.isNotEmpty)
            Reveal(order: 4, child: _goalsCard(context, data, money)),
          Reveal(
            order: 5,
            child: _recentCard(context, data, money, categories),
          ),
        ],
      ),
    ];
  }

  Widget _budgetsCard(BuildContext context, DashboardData data) {
    final total =
        data.budgetsOnTrack + data.budgetsWarning + data.budgetsExceeded;
    return SectionCard(
      title: 'Budgets this month',
      icon: Icons.account_balance_wallet_outlined,
      action: TextButton(
        onPressed: () => context.go(AppRoutes.budgets),
        child: const Text('View budgets'),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (total > 0) ...[
            _BudgetSplit(
              onTrack: data.budgetsOnTrack,
              warning: data.budgetsWarning,
              exceeded: data.budgetsExceeded,
            ),
            const SizedBox(height: AppSpacing.md),
          ],
          Text(
            total == 0
                ? 'No budgets for this month yet.'
                : '${data.budgetsOnTrack} on track · ${data.budgetsWarning} '
                      'near the limit · ${data.budgetsExceeded} over budget',
          ),
        ],
      ),
    );
  }

  Widget _goalsCard(
    BuildContext context,
    DashboardData data,
    String Function(String amount) money,
  ) => SectionCard(
    title: 'Savings goals',
    icon: Icons.savings_outlined,
    action: TextButton(
      onPressed: () => context.go(AppRoutes.goals),
      child: const Text('View goals'),
    ),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final (index, goal) in data.goals.indexed) ...[
          if (index > 0) const SizedBox(height: AppSpacing.lg),
          Text('${goal.name}: ${money(goal.saved)} of ${money(goal.target)}'),
          const SizedBox(height: AppSpacing.sm),
          StatusProgress(percent: goal.percent, status: goal.status),
        ],
      ],
    ),
  );

  Widget _recentCard(
    BuildContext context,
    DashboardData data,
    String Function(String amount, {bool signed}) money,
    List<Category> categories,
  ) {
    final theme = Theme.of(context);
    return SectionCard(
      title: 'Recent transactions',
      icon: Icons.receipt_long_outlined,
      action: TextButton(
        onPressed: () => context.go(AppRoutes.transactions),
        child: const Text('See all'),
      ),
      child: data.recent.isEmpty
          ? const EmptyState(
              icon: Icons.receipt_long_outlined,
              title: 'Nothing this month yet',
              message: 'Expenses and income you add show up here.',
            )
          : Column(
              children: [
                for (final t in data.recent)
                  _recentRow(theme, t, money, categories),
              ],
            ),
    );
  }

  Widget _recentRow(
    ThemeData theme,
    RecentTransaction t,
    String Function(String amount, {bool signed}) money,
    List<Category> categories,
  ) {
    final income = t.type == 'income';
    final category = _categoryNamed(categories, t.categoryName, t.type);
    return AmountTile(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.sm),
      leading: income && category == null
          ? const CategoryAvatar(icon: 'payments', color: '#00897B', size: 36)
          : CategoryAvatar(
              icon: category?.icon,
              color: category?.color,
              size: 36,
            ),
      title: t.merchant ?? t.categoryName ?? 'Income',
      subtitle: [
        if (t.merchant != null && t.categoryName != null) t.categoryName!,
        Dates.dayHeading(t.occurredOn),
      ].join(' · '),
      amount: income ? money(t.amount, signed: true) : '−${money(t.amount)}',
      amountStyle: theme.textTheme.titleSmall?.copyWith(
        fontWeight: FontWeight.w600,
        color: income ? theme.colorScheme.primary : null,
      ),
    );
  }

  /// The category a recent transaction names, with a sub-category taking its
  /// main category's icon and colour when it has none of its own.
  static Category? _categoryNamed(
    List<Category> categories,
    String? name,
    String type,
  ) {
    if (name == null) {
      return null;
    }
    final matches = categories.where((c) => c.name == name).toList();
    final category =
        matches.where((c) => c.kind == type).firstOrNull ?? matches.firstOrNull;
    if (category == null ||
        category.icon != null ||
        category.parentId == null) {
      return category;
    }
    return categories.where((c) => c.id == category.parentId).firstOrNull ??
        category;
  }
}

/// How this month's income and spending compare with the month before, from
/// the six-month trend; null when that month is not in it or had nothing.
class _Change {
  const _Change({
    required this.income,
    required this.expense,
    required this.month,
  });

  final double? income;
  final double? expense;

  /// The month before, "2026-10".
  final String month;

  static _Change? of(List<TrendMonth>? trend, DashboardData data) {
    if (trend == null) {
      return null;
    }
    final index = trend.indexWhere((m) => m.month == data.month);
    if (index < 1) {
      return null;
    }
    final before = trend[index - 1];
    double? percent(String now, String then) {
      final earlier = double.parse(then);
      return earlier == 0
          ? null
          : (double.parse(now) - earlier) / earlier * 100;
    }

    return _Change(
      income: percent(data.income, before.income),
      expense: percent(data.expense, before.expense),
      month: before.month,
    );
  }

  TrendBadge? badge({required bool income}) {
    final value = income ? this.income : expense;
    return value == null
        ? null
        : TrendBadge(
            percent: value,
            goodWhenUp: income,
            comparedWith: Months.short(month),
            comparedWithInFull: Months.label(month),
          );
  }
}

/// The net balance on the hero card, and income and spending beside it (wide)
/// or below it (phone).
class _Summary extends StatelessWidget {
  const _Summary({
    required this.net,
    required this.income,
    required this.expense,
    required this.savingsRate,
    required this.trend,
  });

  final String net;
  final String income;
  final String expense;
  final String savingsRate;
  final _Change? trend;

  @override
  Widget build(BuildContext context) {
    final hero = _NetCard(net: net, savingsRate: savingsRate);
    final incomeCard = StatCard(
      label: 'Income',
      amount: income,
      icon: Icons.south_west,
      trend: trend?.badge(income: true),
    );
    final expenseCard = StatCard(
      label: 'Expenses',
      amount: expense,
      icon: Icons.north_east,
      trend: trend?.badge(income: false),
    );
    return LayoutBuilder(
      builder: (context, constraints) {
        final width = constraints.maxWidth;
        // Side by side only when the amounts have room to stay readable.
        final scale = MediaQuery.textScalerOf(context).scale(1);
        final statsSideBySide = width >= 340 && scale <= 1.3;
        final stats = statsSideBySide
            ? IntrinsicHeight(
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Expanded(child: incomeCard),
                    const SizedBox(width: AppSpacing.md),
                    Expanded(child: expenseCard),
                  ],
                ),
              )
            : Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  incomeCard,
                  const SizedBox(height: AppSpacing.md),
                  expenseCard,
                ],
              );
        if (width >= AppLayout.twoColumnMinWidth && statsSideBySide) {
          return IntrinsicHeight(
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Expanded(child: hero),
                const SizedBox(width: AppSpacing.lg),
                Expanded(child: stats),
              ],
            ),
          );
        }
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            hero,
            const SizedBox(height: AppSpacing.md),
            stats,
          ],
        );
      },
    );
  }
}

class _NetCard extends StatelessWidget {
  const _NetCard({required this.net, required this.savingsRate});

  final String net;
  final String savingsRate;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    // Theme text styles carry their own colour, so each one is given the
    // card's, which keeps 4.5:1 on the gradient.
    final foreground = HeroCard.foregroundOf(context);
    TextStyle? on(TextStyle? style) => style?.copyWith(color: foreground);
    return HeroCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Row(
            children: [
              const ExcludeSemantics(
                child: Icon(Icons.account_balance_wallet_outlined, size: 20),
              ),
              const SizedBox(width: AppSpacing.sm),
              Expanded(
                child: Text(
                  'Net balance',
                  style: on(theme.textTheme.titleSmall),
                ),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.sm),
          FittedBox(
            fit: BoxFit.scaleDown,
            alignment: AlignmentDirectional.centerStart,
            child: Text(
              net,
              style: on(
                theme.textTheme.displaySmall?.copyWith(
                  fontWeight: FontWeight.w700,
                ),
              ),
            ),
          ),
          const SizedBox(height: AppSpacing.lg),
          Wrap(
            crossAxisAlignment: WrapCrossAlignment.center,
            spacing: AppSpacing.sm,
            children: [
              Text(
                savingsRate,
                style: on(
                  theme.textTheme.titleMedium?.copyWith(
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
              Text('savings rate', style: on(theme.textTheme.bodyMedium)),
            ],
          ),
        ],
      ),
    );
  }
}

/// Budgets this month as one bar split into on track, near the limit and over
/// budget. Decoration: the counts are written out below it.
class _BudgetSplit extends StatelessWidget {
  const _BudgetSplit({
    required this.onTrack,
    required this.warning,
    required this.exceeded,
  });

  final int onTrack;
  final int warning;
  final int exceeded;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    final amber = theme.brightness == Brightness.light
        ? AppColors.amber700
        : AppColors.amber300;
    return ExcludeSemantics(
      child: ClipRRect(
        borderRadius: BorderRadius.circular(6),
        child: SizedBox(
          height: 12,
          child: Row(
            children: [
              for (final (count, color) in [
                (onTrack, scheme.primary),
                (warning, amber),
                (exceeded, scheme.error),
              ])
                if (count > 0)
                  Expanded(
                    flex: count,
                    child: ColoredBox(color: color),
                  ),
            ],
          ),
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

/// The top categories, each with its badge, amount, share and a bar of that
/// share. Screen readers hear one summary of all of them.
class _CategoryBreakdown extends StatelessWidget {
  const _CategoryBreakdown({required this.items, required this.money});

  final List<CategorySpend> items;
  final String Function(String amount) money;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final shown = items.take(DashboardScreen.maxCategories).toList();
    final more = items.length - shown.length;
    final summary = items
        .map((i) => '${i.name} ${money(i.amount)}, ${i.percent} percent')
        .join('; ');
    return Semantics(
      container: true,
      label: 'Spending by category: $summary',
      excludeSemantics: true,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (final (index, item) in shown.indexed) ...[
            if (index > 0) const SizedBox(height: AppSpacing.md),
            AmountTile(
              padding: EdgeInsets.zero,
              leading: CategoryAvatar(
                icon: item.icon,
                color: item.color ?? _palette[index % _palette.length],
                size: 36,
              ),
              title: item.name,
              subtitle: '${item.percent}%',
              amount: money(item.amount),
              amountStyle: Theme.of(context).textTheme.titleSmall
                  ?.copyWith(fontWeight: FontWeight.w600),
            ),
            Padding(
              // Under the name, past the badge.
              padding: const EdgeInsetsDirectional.only(start: 36 + 16),
              child: LinearProgressIndicator(
                value: ((double.tryParse(item.percent) ?? 0) / 100).clamp(
                  0.0,
                  1.0,
                ),
                minHeight: 8,
                borderRadius: BorderRadius.circular(4),
                color:
                    colorFromHex(item.color) ??
                    colorFromHex(_palette[index % _palette.length]),
                backgroundColor: scheme.surfaceContainerHighest,
              ),
            ),
          ],
          if (more > 0) ...[
            const SizedBox(height: AppSpacing.md),
            Text(
              more == 1 ? 'And 1 more category' : 'And $more more categories',
              style: Theme.of(context).textTheme.bodySmall
                  ?.copyWith(color: scheme.onSurfaceVariant),
            ),
          ],
        ],
      ),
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
        height: 200,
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
        Container(
          width: 12,
          height: 12,
          decoration: BoxDecoration(
            color: color,
            borderRadius: BorderRadius.circular(3),
          ),
        ),
        const SizedBox(width: 6),
        Text(label),
      ],
    );
    const top = BorderRadius.vertical(top: Radius.circular(4));
    return Column(
      children: [
        Semantics(
          container: true,
          label: 'Income and expenses by month: $summary',
          excludeSemantics: true,
          child: SizedBox(
            height: 200,
            child: BarChart(
              BarChartData(
                barTouchData: BarTouchData(enabled: false),
                gridData: FlGridData(
                  drawVerticalLine: false,
                  getDrawingHorizontalLine: (_) => FlLine(
                    color: scheme.outlineVariant,
                    strokeWidth: 1,
                    dashArray: const [4, 4],
                  ),
                ),
                borderData: FlBorderData(show: false),
                titlesData: FlTitlesData(
                  leftTitles: const AxisTitles(),
                  rightTitles: const AxisTitles(),
                  topTitles: const AxisTitles(),
                  bottomTitles: AxisTitles(
                    sideTitles: SideTitles(
                      showTitles: true,
                      getTitlesWidget: (value, meta) => Padding(
                        padding: const EdgeInsets.only(top: 6),
                        child: Text(Months.short(months[value.toInt()].month)),
                      ),
                    ),
                  ),
                ),
                barGroups: [
                  for (final (index, m) in months.indexed)
                    BarChartGroupData(
                      x: index,
                      barsSpace: 4,
                      barRods: [
                        BarChartRodData(
                          toY: double.parse(m.income),
                          color: scheme.primary,
                          width: 10,
                          borderRadius: top,
                        ),
                        BarChartRodData(
                          toY: double.parse(m.expense),
                          color: scheme.secondary,
                          width: 10,
                          borderRadius: top,
                        ),
                      ],
                    ),
                ],
              ),
            ),
          ),
        ),
        const SizedBox(height: AppSpacing.md),
        Wrap(
          spacing: AppSpacing.lg,
          children: [
            key(scheme.primary, 'Income'),
            key(scheme.secondary, 'Expenses'),
          ],
        ),
      ],
    );
  }
}
