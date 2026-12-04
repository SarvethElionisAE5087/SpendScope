/// Calendar months as the API names them ("2026-12") and as screens show them.
abstract final class Months {
  static const List<String> _names = [
    'January',
    'February',
    'March',
    'April',
    'May',
    'June',
    'July',
    'August',
    'September',
    'October',
    'November',
    'December',
  ];

  /// "2026-12" for the month containing [date].
  static String key(DateTime date) =>
      '${date.year.toString().padLeft(4, '0')}-'
      '${date.month.toString().padLeft(2, '0')}';

  /// This month's key on this device.
  static String current() => key(DateTime.now());

  /// The month [count] months after [month] (negative for before).
  static String add(String month, int count) {
    final year = int.parse(month.substring(0, 4));
    final index = year * 12 + int.parse(month.substring(5, 7)) - 1 + count;
    return key(DateTime(index ~/ 12, index % 12 + 1));
  }

  /// "December 2026".
  static String label(String month) =>
      '${_names[int.parse(month.substring(5, 7)) - 1]} ${month.substring(0, 4)}';

  /// "Dec".
  static String short(String month) =>
      _names[int.parse(month.substring(5, 7)) - 1].substring(0, 3);
}
