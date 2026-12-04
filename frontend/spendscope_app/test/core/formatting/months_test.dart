import 'package:flutter_test/flutter_test.dart';

import 'package:spendscope_app/core/formatting/months.dart';

void main() {
  test('names months the way the API does', () {
    expect(Months.key(DateTime(2026, 3, 31)), '2026-03');
    expect(Months.label('2026-12'), 'December 2026');
    expect(Months.short('2026-01'), 'Jan');
  });

  test('moves across year boundaries', () {
    expect(Months.add('2026-12', 1), '2027-01');
    expect(Months.add('2026-01', -1), '2025-12');
    expect(Months.add('2026-05', -17), '2024-12');
  });
}
