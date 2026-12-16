import 'package:material_ui/material_ui.dart';

/// An assistant answer as the chat shows it (T-524).
///
/// Only two things are formatted: `**bold**` becomes bold, and a line that
/// starts with "- " or "* " becomes a bullet. Everything else stays as typed,
/// including any link or markdown the model writes anyway: no span ever gets a
/// tap handler. An answer can repeat text from the user's records, such as a
/// category name, so at most it can make that text bold.
TextSpan answerSpan(String text, {TextStyle? style}) {
  final lines = text.split('\n');
  return TextSpan(
    style: style,
    children: [
      for (var index = 0; index < lines.length; index++) ...[
        if (index > 0) const TextSpan(text: '\n'),
        ..._boldSpans(_bulleted(lines[index])),
      ],
    ],
  );
}

final RegExp _bullet = RegExp(r'^\s*[-*]\s+');
final RegExp _bold = RegExp(r'\*\*(.+?)\*\*');

String _bulleted(String line) {
  final match = _bullet.firstMatch(line);
  return match == null ? line : '• ${line.substring(match.end)}';
}

List<InlineSpan> _boldSpans(String line) {
  final spans = <InlineSpan>[];
  var at = 0;
  for (final match in _bold.allMatches(line)) {
    if (match.start > at) {
      spans.add(TextSpan(text: line.substring(at, match.start)));
    }
    spans.add(
      TextSpan(
        text: match[1],
        style: const TextStyle(fontWeight: FontWeight.w700),
      ),
    );
    at = match.end;
  }
  if (at < line.length) {
    spans.add(TextSpan(text: line.substring(at)));
  }
  return spans;
}
