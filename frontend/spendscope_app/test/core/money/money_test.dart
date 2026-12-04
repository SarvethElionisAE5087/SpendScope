import 'package:decimal/decimal.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:spendscope_app/core/formatting/dates.dart';
import 'package:spendscope_app/core/money/money.dart';

Money inr(String amount) => Money.fromApi(amount, 'INR');

void main() {
  group('Money', () {
    test('arithmetic is exact, unlike double', () {
      expect(inr('0.1') + inr('0.2'), inr('0.3'));
      expect(0.1 + 0.2 == 0.3, isFalse); // why amounts are never doubles
      expect((inr('100.00') - inr('0.01')).toApi(), '99.99');
    });

    test('round-trips API strings with 2 decimals', () {
      expect(inr('1250.5').toApi(), '1250.50');
      expect(inr('999999999999.99').toApi(), '999999999999.99');
    });

    test('refuses to mix currencies', () {
      expect(
        () => inr('1') + Money.fromApi('1', 'USD'),
        throwsA(isA<ArgumentError>()),
      );
    });

    test('compares by amount', () {
      expect(inr('10.00').compareTo(inr('9.99')), greaterThan(0));
      expect(inr('10.0'), inr('10.00'));
    });
  });

  group('formatting', () {
    test('en-IN uses Indian digit grouping', () {
      expect(inr('0.5').format(), '₹0.50');
      expect(inr('999').format(), '₹999.00');
      expect(inr('1000').format(), '₹1,000.00');
      expect(inr('100000').format(), '₹1,00,000.00');
      expect(inr('12345678.9').format(), '₹1,23,45,678.90');
      expect(inr('999999999999.99').format(), '₹9,99,99,99,99,999.99');
    });

    test('other locales group by thousands', () {
      final usd = Money.fromApi('1234567.5', 'USD');
      expect(usd.format(locale: 'en-US'), r'$1,234,567.50');
      expect(inr('100000').format(locale: 'en-GB'), '₹100,000.00');
    });

    test('signs and unknown currencies', () {
      expect(inr('-450').format(), '−₹450.00');
      expect(inr('450').format(signed: true), '+₹450.00');
      expect(Money.zero('INR').format(signed: true), '₹0.00');
      expect(Money.fromApi('10', 'JPY').format(), 'JPY 10.00');
    });
  });

  group('MoneyInput', () {
    test('accepts amounts as people type them', () {
      expect(MoneyInput.tryParse('1250.5'), Decimal.parse('1250.5'));
      expect(MoneyInput.tryParse('1,00,000'), Decimal.parse('100000'));
      expect(MoneyInput.tryParse(' 45 000.00 '), Decimal.parse('45000'));
      expect(MoneyInput.validate('0.01'), isNull);
    });

    test('rejects what the API would reject', () {
      expect(MoneyInput.validate(''), 'Enter an amount.');
      expect(MoneyInput.validate('', required: false), isNull);
      expect(MoneyInput.validate('0'), 'Enter an amount greater than 0.');
      expect(MoneyInput.validate('1.234'), contains('at most 2 decimals'));
      expect(MoneyInput.validate('-5'), contains('at most 2 decimals'));
      expect(MoneyInput.validate('abc'), contains('at most 2 decimals'));
      expect(MoneyInput.validate('1000000000000'), 'That amount is too large.');
      expect(MoneyInput.tryParse('1e3'), isNull);
    });
  });

  group('Dates', () {
    final today = DateTime(2026, 12, 4);

    test('API dates', () {
      expect(Dates.toApi(DateTime(2026, 3, 7)), '2026-03-07');
      expect(Dates.fromApi('2026-03-07'), DateTime(2026, 3, 7));
    });

    test('day headings', () {
      expect(Dates.dayHeading(today, today: today), 'Today');
      expect(
        Dates.dayHeading(DateTime(2026, 12, 3), today: today),
        'Yesterday',
      );
      expect(
        Dates.dayHeading(DateTime(2026, 12, 1), today: today),
        'Tue, 1 Dec',
      );
      expect(
        Dates.dayHeading(DateTime(2025, 12, 31), today: today),
        'Wed, 31 Dec 2025',
      );
    });
  });
}
