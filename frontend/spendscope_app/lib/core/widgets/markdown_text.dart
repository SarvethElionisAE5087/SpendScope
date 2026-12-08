import 'package:material_ui/material_ui.dart';

/// Shows the small Markdown subset used by the legal documents (T-407):
/// `#`/`##` headings, paragraphs, `-` and `1.` lists, tables, `**bold**`,
/// `` `code` `` and `[links](target)`. A tapped link calls [onLink] with its
/// target. Written by hand to avoid a dependency for two static documents.
class MarkdownText extends StatelessWidget {
  const MarkdownText(this.source, {super.key, this.onLink});

  final String source;
  final ValueChanged<String>? onLink;

  static final RegExp _numbered = RegExp(r'^(\d+)\. (.*)$');
  static final RegExp _separatorRow = RegExp(r'^\|[\s|:-]+\|$');
  static final RegExp _inline = RegExp(
    r'\*\*(.+?)\*\*|`([^`]+)`|\[([^\]]+)\]\(([^)]+)\)',
  );

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final blocks = <Widget>[];
    final paragraph = <String>[];
    List<String>? tableHeader;

    void flushParagraph() {
      if (paragraph.isNotEmpty) {
        blocks.add(_block(_rich(context, paragraph.join(' '))));
        paragraph.clear();
      }
    }

    for (final raw in source.split('\n')) {
      final line = raw.trimRight();
      if (!line.startsWith('|')) {
        tableHeader = null;
      }
      if (line.isEmpty) {
        flushParagraph();
      } else if (line.startsWith('# ') || line.startsWith('## ')) {
        flushParagraph();
        final top = line.startsWith('# ');
        blocks.add(
          Padding(
            padding: EdgeInsets.only(top: top ? 8 : 20, bottom: 8),
            child: Semantics(
              header: true,
              child: Text(
                line.substring(top ? 2 : 3),
                style: top
                    ? theme.textTheme.headlineSmall
                    : theme.textTheme.titleLarge,
              ),
            ),
          ),
        );
      } else if (line.startsWith('- ')) {
        flushParagraph();
        blocks.add(_item(context, '•', line.substring(2)));
      } else if (_numbered.hasMatch(line)) {
        flushParagraph();
        final match = _numbered.firstMatch(line)!;
        blocks.add(_item(context, '${match.group(1)}.', match.group(2)!));
      } else if (line.startsWith('|')) {
        flushParagraph();
        if (_separatorRow.hasMatch(line)) {
          continue;
        }
        final cells = line
            .substring(1, line.length - 1)
            .split('|')
            .map((cell) => cell.trim())
            .toList();
        if (tableHeader == null) {
          tableHeader = cells;
        } else {
          blocks.add(_tableRow(context, tableHeader, cells));
        }
      } else {
        paragraph.add(line);
      }
    }
    flushParagraph();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: blocks,
    );
  }

  Widget _block(Widget child) =>
      Padding(padding: const EdgeInsets.only(bottom: 12), child: child);

  Widget _item(BuildContext context, String marker, String text) => Padding(
    padding: const EdgeInsets.only(left: 8, bottom: 8),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SizedBox(width: 24, child: Text(marker)),
        Expanded(child: _rich(context, text)),
      ],
    ),
  );

  /// A table row as a small card: the first cell as its title, the others
  /// labelled with their column headings, which reads well on phones.
  Widget _tableRow(
    BuildContext context,
    List<String> header,
    List<String> cells,
  ) => Card(
    margin: const EdgeInsets.only(bottom: 8),
    child: Padding(
      padding: const EdgeInsets.all(12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          _rich(context, '**${cells.first.replaceAll('**', '')}**'),
          for (var i = 1; i < cells.length && i < header.length; i++)
            Padding(
              padding: const EdgeInsets.only(top: 6),
              child: _rich(context, '**${_label(header[i])}** ${cells[i]}'),
            ),
        ],
      ),
    ),
  );

  /// A column heading as a label: "Why" -> "Why:", "Required?" stays.
  static String _label(String heading) =>
      heading.endsWith('?') ? heading : '$heading:';

  Widget _rich(BuildContext context, String text) {
    final theme = Theme.of(context);
    final base = theme.textTheme.bodyMedium;
    final spans = <InlineSpan>[];
    var start = 0;
    for (final match in _inline.allMatches(text)) {
      if (match.start > start) {
        spans.add(TextSpan(text: text.substring(start, match.start)));
      }
      if (match.group(1) != null) {
        spans.add(
          TextSpan(
            text: match.group(1),
            style: const TextStyle(fontWeight: FontWeight.w700),
          ),
        );
      } else if (match.group(2) != null) {
        spans.add(TextSpan(text: match.group(2)));
      } else {
        final label = match.group(3)!;
        final target = match.group(4)!;
        spans.add(
          WidgetSpan(
            alignment: PlaceholderAlignment.baseline,
            baseline: TextBaseline.alphabetic,
            child: Semantics(
              link: true,
              child: InkWell(
                onTap: onLink == null ? null : () => onLink!(target),
                child: Text(
                  label,
                  style: base?.copyWith(
                    color: theme.colorScheme.primary,
                    decoration: TextDecoration.underline,
                  ),
                ),
              ),
            ),
          ),
        );
      }
      start = match.end;
    }
    if (start < text.length) {
      spans.add(TextSpan(text: text.substring(start)));
    }
    return Text.rich(TextSpan(style: base, children: spans));
  }
}
