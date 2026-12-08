// T-408 accessibility pass: every main screen at twice the normal text size on
// a small phone (320 x 568), with realistic data. A layout overflow fails the
// test, and each screen must still meet the tap-target, label and contrast
// guidelines (expectAccessible).
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';

import '../helpers/fake_backend.dart';
import '../helpers/fixtures.dart';
import '../helpers/pump_app.dart';

const double largeText = 2.0;

final Map<String, dynamic> food = categoryJson(
  id: 'c-food',
  name: 'Groceries and household supplies',
  icon: 'shopping_cart',
  color: '#43A047',
);

Map<String, dynamic> budget(String id, Map<String, dynamic>? category) => {
  'id': id,
  'category': category == null
      ? null
      : {
          'id': category['id'],
          'name': category['name'],
          'icon': category['icon'],
          'color': category['color'],
        },
  'month': '2026-12',
  'amount': '125000.00',
  'repeats_monthly': true,
  'alert_thresholds': [80, 100],
  'spent': '131250.50',
  'remaining': '-6250.50',
  'percent_used': '105.00',
  'status': 'exceeded',
};

/// A signed-in (or, with [signedIn] false, signed-out) app with long names and
/// large amounts everywhere, which is where large text breaks layouts.
Future<void> openApp(
  WidgetTester tester, {
  bool signedIn = true,
  bool onboarded = true,
  bool acceptedTerms = true,
}) async {
  final session = savedSession(
    onboardingCompleted: onboarded,
    acceptedCurrentTerms: acceptedTerms,
  );
  final fund = goalJson(
    name: 'Emergency fund for the whole family',
    target: '1000000.00',
    saved: '325000.00',
    percent: '32.50',
  );
  session.backend
    ..reply('GET', 'categories', 200, {
      'items': [food],
    })
    ..reply('GET', 'income-sources', 200, {
      'items': [incomeSourceJson(id: 's1', name: 'Salary from the day job')],
    })
    ..reply(
      'GET',
      'transactions',
      200,
      pageJson(
        [
          transactionJson(
            id: 't1',
            amount: '123456.78',
            occurredOn: '2026-12-01',
            category: food,
            merchant: 'Fresh Mart Supermarket Anna Nagar',
            note: 'Monthly groceries',
          ),
        ],
        income: '9999999.99',
        expense: '1234567.89',
      ),
    )
    ..reply(
      'GET',
      'analytics/dashboard',
      200,
      dashboardJson(
        income: '9999999.99',
        expense: '1234567.89',
        savingsRate: '87.65',
        byCategory: [
          {
            'category_id': 'c-food',
            'name': food['name'],
            'icon': food['icon'],
            'color': food['color'],
            'amount': '1234567.89',
            'percent': '100.00',
          },
        ],
        budgets: {'on_track': 3, 'warning': 2, 'exceeded': 1},
        goals: [
          {
            'id': 'g1',
            'name': fund['name'],
            'saved': fund['saved'],
            'target': fund['target_amount'],
            'percent': fund['percent'],
            'status': 'active',
          },
        ],
        recent: [
          {
            'id': 't1',
            'type': 'expense',
            'amount': '123456.78',
            'occurred_on': '2026-12-01',
            'merchant': 'Fresh Mart Supermarket Anna Nagar',
            'category_name': food['name'],
          },
        ],
      ),
    )
    ..reply('GET', 'budgets', 200, {
      'month': '2026-12',
      'items': [budget('b1', food)],
      'overall': budget('b0', null),
    })
    ..reply('GET', 'goals', 200, {
      'items': [fund],
    })
    // A scanned UPI screenshot with both kinds of warning.
    ..reply('GET', 'receipts/r1', 200, {
      'id': 'r1',
      'kind': 'upi_screenshot',
      'status': 'processed',
      'extracted': {
        'payee_name': 'Fresh Mart Supermarket Anna Nagar',
        'amount': '123456.78',
        'date': '2026-12-01',
        'warnings': ['payment_failed', 'duplicate_upi_reference'],
      },
      'failure_reason': null,
      'transaction_id': null,
    })
    ..reply('GET', 'goals/g1', 200, fund)
    ..reply('GET', 'goals/g1/contributions', 200, {
      'items': [
        {
          'id': 'k1',
          'goal_id': 'g1',
          'amount': '325000.00',
          'contributed_on': '2026-11-30',
          'note': 'Annual bonus',
        },
      ],
    });
  await pumpSpendScopeApp(
    tester,
    size: smallPhoneSize,
    textScale: largeText,
    backend: signedIn ? session.backend : FakeBackend(),
    tokenStore: signedIn ? session.store : null,
  );
}

/// Opens an item of the More list, scrolling to it first: with large text the
/// list is longer than the screen and builds lower items only when shown.
Future<void> openMoreItem(WidgetTester tester, String label) async {
  await openSection(tester, 'More');
  final item = find.widgetWithText(ListTile, label);
  await tester.scrollUntilVisible(
    item,
    100,
    scrollable: find.byType(Scrollable).first,
  );
  await tapAndSettle(tester, item);
}

Future<void> check(WidgetTester tester) async {
  final semantics = tester.ensureSemantics();
  await expectAccessible(tester);
  semantics.dispose();
}

void main() {
  final signedInScreens = <String, Future<void> Function(WidgetTester)>{
    'dashboard': (tester) async {},
    'transactions': (tester) => openSection(tester, 'Transactions'),
    'transaction form': (tester) async {
      await openSection(tester, 'Transactions');
      await tapAndSettle(tester, find.byTooltip('Add transaction'));
    },
    'scan receipt': (tester) async {
      await openSection(tester, 'Transactions');
      await tapAndSettle(tester, find.byTooltip('Scan receipt'));
    },
    'receipt review': (tester) async {
      GoRouter.of(tester.element(find.byType(Scaffold).first))
          .go(AppRoutes.receiptReview('r1'));
      await tester.pumpAndSettle();
      expect(find.text('Check receipt'), findsOneWidget);
    },
    'budgets': (tester) => openSection(tester, 'Budgets'),
    'budget dialog': (tester) async {
      await openSection(tester, 'Budgets');
      await tapAndSettle(tester, find.byTooltip('Add budget'));
    },
    'goals': (tester) => openSection(tester, 'Goals'),
    'goal page': (tester) async {
      await openSection(tester, 'Goals');
      await tapAndSettle(
        tester,
        find.text('Emergency fund for the whole family'),
      );
    },
    'add money dialog': (tester) async {
      await openSection(tester, 'Goals');
      await tapAndSettle(
        tester,
        find.text('Emergency fund for the whole family'),
      );
      await tapAndSettle(
        tester,
        find.widgetWithText(FilledButton, 'Add money'),
      );
    },
    'more': (tester) => openSection(tester, 'More'),
    'categories': (tester) => openMoreItem(tester, 'Categories'),
    'income sources': (tester) => openMoreItem(tester, 'Income sources'),
    'privacy notice': (tester) => openMoreItem(tester, 'Privacy Notice'),
    'delete account': (tester) => openMoreItem(tester, 'Delete account'),
  };

  for (final MapEntry(key: name, value: open) in signedInScreens.entries) {
    testWidgets('$name: large text on a small phone', (tester) async {
      await openApp(tester);
      await open(tester);
      await check(tester);
    });
  }

  testWidgets('updated terms: large text on a small phone', (tester) async {
    await openApp(tester, acceptedTerms: false);
    expect(find.text('Please review our updated terms'), findsOneWidget);
    await check(tester);
  });

  testWidgets('onboarding: large text on a small phone', (tester) async {
    await openApp(tester, onboarded: false);
    expect(find.text('Currency and region'), findsOneWidget);
    await check(tester);
  });

  final signedOutScreens = <String, Future<void> Function(WidgetTester)>{
    'welcome': (tester) async {},
    'login': (tester) => tapAndSettle(tester, find.text('Log in')),
    'registration': (tester) => tapAndSettle(tester, find.text('Get Started')),
  };
  for (final MapEntry(key: name, value: open) in signedOutScreens.entries) {
    testWidgets('$name: large text on a small phone', (tester) async {
      await openApp(tester, signedIn: false);
      await open(tester);
      await check(tester);
    });
  }
}
