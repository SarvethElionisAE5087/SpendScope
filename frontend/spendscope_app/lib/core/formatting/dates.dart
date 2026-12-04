/// Calendar dates as the API and the screens need them. A transaction's date is
/// the user's local calendar date, not a moment in time (docs/DATABASE.md §1).
abstract final class Dates {
  static const List<String> _weekdays = [
    'Mon',
    'Tue',
    'Wed',
    'Thu',
    'Fri',
    'Sat',
    'Sun',
  ];
  static const List<String> _months = [
    'Jan',
    'Feb',
    'Mar',
    'Apr',
    'May',
    'Jun',
    'Jul',
    'Aug',
    'Sep',
    'Oct',
    'Nov',
    'Dec',
  ];

  /// Today's local date, without a time.
  static DateTime today() {
    final now = DateTime.now();
    return DateTime(now.year, now.month, now.day);
  }

  /// "2026-12-01".
  static String toApi(DateTime date) =>
      '${date.year.toString().padLeft(4, '0')}-'
      '${date.month.toString().padLeft(2, '0')}-'
      '${date.day.toString().padLeft(2, '0')}';

  /// From "2026-12-01".
  static DateTime fromApi(String value) {
    final parsed = DateTime.parse(value);
    return DateTime(parsed.year, parsed.month, parsed.day);
  }

  /// "1 Dec 2026".
  static String short(DateTime date) =>
      '${date.day} ${_months[date.month - 1]} ${date.year}';

  /// A list heading: "Today", "Yesterday", "Mon, 1 Dec", or with the year
  /// when it is not the current year.
  static String dayHeading(DateTime date, {DateTime? today}) {
    final reference = today ?? Dates.today();
    final difference = reference.difference(date).inDays;
    if (difference == 0) {
      return 'Today';
    }
    if (difference == 1) {
      return 'Yesterday';
    }
    final label =
        '${_weekdays[date.weekday - 1]}, ${date.day} ${_months[date.month - 1]}';
    return date.year == reference.year ? label : '$label ${date.year}';
  }
}
