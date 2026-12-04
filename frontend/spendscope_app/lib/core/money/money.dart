import 'package:decimal/decimal.dart';

/// An exact amount of money in one currency (decision D-02, backlog T-012).
///
/// Amounts are `Decimal`, never `double`: 0.1 + 0.2 is exactly 0.3. The API sends
/// and receives amounts as decimal strings such as "1250.50".
class Money implements Comparable<Money> {
  const Money(this.amount, this.currency);

  /// From an API amount string, such as "1250.50".
  factory Money.fromApi(String amount, String currency) =>
      Money(Decimal.parse(amount), currency);

  factory Money.zero(String currency) => Money(Decimal.zero, currency);

  final Decimal amount;

  /// ISO 4217 code, such as INR.
  final String currency;

  bool get isZero => amount == Decimal.zero;

  /// The amount for an API request: a decimal string with 2 decimals.
  String toApi() => amount.toStringAsFixed(2);

  Money operator +(Money other) {
    _checkCurrency(other);
    return Money(amount + other.amount, currency);
  }

  Money operator -(Money other) {
    _checkCurrency(other);
    return Money(amount - other.amount, currency);
  }

  @override
  int compareTo(Money other) {
    _checkCurrency(other);
    return amount.compareTo(other.amount);
  }

  /// Formats for display, for example `₹1,00,000.00` (en-IN) or `$100,000.00`.
  String format({String locale = 'en-IN', bool signed = false}) =>
      MoneyFormat.format(this, locale: locale, signed: signed);

  void _checkCurrency(Money other) {
    if (other.currency != currency) {
      throw ArgumentError(
        'Cannot combine $currency with ${other.currency} amounts.',
      );
    }
  }

  @override
  bool operator ==(Object other) =>
      other is Money && other.currency == currency && other.amount == amount;

  @override
  int get hashCode => Object.hash(amount, currency);

  @override
  String toString() => '$currency ${toApi()}';
}

/// Display formatting for [Money]. Written by hand rather than with `intl`,
/// whose number formatting goes through `double`.
abstract final class MoneyFormat {
  static const Map<String, String> _symbols = {
    'INR': '₹',
    'USD': r'$',
    'EUR': '€',
    'GBP': '£',
    'AED': 'AED ',
    'SGD': r'S$',
    'AUD': r'A$',
    'CAD': r'C$',
  };

  /// The currency's symbol, or its code followed by a space.
  static String symbol(String currency) => _symbols[currency] ?? '$currency ';

  static String format(
    Money money, {
    String locale = 'en-IN',
    bool signed = false,
  }) {
    final negative = money.amount < Decimal.zero;
    final fixed = money.amount.abs().round(scale: 2).toStringAsFixed(2);
    final point = fixed.indexOf('.');
    final whole = fixed.substring(0, point);
    final fraction = fixed.substring(point + 1);
    final grouped = locale == 'en-IN' ? _indian(whole) : _thousands(whole);
    final sign = negative ? '−' : (signed && !money.isZero ? '+' : '');
    return '$sign${symbol(money.currency)}$grouped.$fraction';
  }

  /// 1,234,567: groups of three.
  static String _thousands(String digits) {
    final buffer = StringBuffer();
    for (var i = 0; i < digits.length; i++) {
      if (i > 0 && (digits.length - i) % 3 == 0) {
        buffer.write(',');
      }
      buffer.write(digits[i]);
    }
    return buffer.toString();
  }

  /// 12,34,567: the last three digits, then groups of two (Indian system).
  static String _indian(String digits) {
    if (digits.length <= 3) {
      return digits;
    }
    final head = digits.substring(0, digits.length - 3);
    final tail = digits.substring(digits.length - 3);
    final buffer = StringBuffer();
    for (var i = 0; i < head.length; i++) {
      if (i > 0 && (head.length - i) % 2 == 0) {
        buffer.write(',');
      }
      buffer.write(head[i]);
    }
    return '$buffer,$tail';
  }
}

/// Checks and reads an amount the user typed, with the same limits as the API
/// (docs/API_DOCUMENTATION.md §3.6).
abstract final class MoneyInput {
  static final Decimal maximum = Decimal.parse('999999999999.99');
  static final RegExp _shape = RegExp(r'^\d+(\.\d{1,2})?$');

  /// Digits with an optional point and up to 2 decimals; commas and spaces
  /// (digit grouping) are ignored.
  static Decimal? tryParse(String text) {
    final cleaned = text.replaceAll(RegExp(r'[\s,]'), '');
    if (!_shape.hasMatch(cleaned)) {
      return null;
    }
    final value = Decimal.parse(cleaned);
    return value > Decimal.zero && value <= maximum ? value : null;
  }

  /// A form validator: null when [text] is a valid amount.
  static String? validate(String? text, {bool required = true}) {
    final value = text?.trim() ?? '';
    if (value.isEmpty) {
      return required ? 'Enter an amount.' : null;
    }
    final cleaned = value.replaceAll(RegExp(r'[\s,]'), '');
    if (!_shape.hasMatch(cleaned)) {
      return 'Enter an amount like 1250.50, with at most 2 decimals.';
    }
    final amount = Decimal.parse(cleaned);
    if (amount <= Decimal.zero) {
      return 'Enter an amount greater than 0.';
    }
    if (amount > maximum) {
      return 'That amount is too large.';
    }
    return null;
  }
}
