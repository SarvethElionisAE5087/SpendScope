import 'package:material_ui/material_ui.dart';

/// A list row ending in an amount, like a ListTile with a trailing amount, but
/// the amount moves below the title when large text leaves no room beside it
/// (T-408). A ListTile's trailing amount fails to lay out at twice the text
/// size on a small phone.
class AmountTile extends StatelessWidget {
  const AmountTile({
    super.key,
    required this.title,
    required this.amount,
    this.subtitle,
    this.leading,
    this.amountStyle,
    this.maxLines,
    this.onTap,
    this.padding = const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
  });

  final String title;
  final String amount;
  final String? subtitle;
  final Widget? leading;
  final TextStyle? amountStyle;

  /// Lines for the title and subtitle; unlimited when null.
  final int? maxLines;
  final VoidCallback? onTap;
  final EdgeInsetsGeometry padding;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final style = amountStyle ?? theme.textTheme.bodyLarge;
    final overflow = maxLines == null ? null : TextOverflow.ellipsis;
    final texts = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          title,
          maxLines: maxLines,
          overflow: overflow,
          style: theme.textTheme.bodyLarge,
        ),
        if (subtitle != null)
          Text(
            subtitle!,
            maxLines: maxLines,
            overflow: overflow,
            style: theme.textTheme.bodyMedium?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
            ),
          ),
      ],
    );
    final amountText = Text(amount, style: style);

    final content = LayoutBuilder(
      builder: (context, constraints) {
        final painter = TextPainter(
          text: TextSpan(text: amount, style: style),
          textDirection: Directionality.of(context),
          textScaler: MediaQuery.textScalerOf(context),
          maxLines: 1,
        )..layout();
        final fitsBeside = painter.width <= constraints.maxWidth * 0.45;
        painter.dispose();
        if (fitsBeside) {
          return Row(
            children: [
              Expanded(child: texts),
              const SizedBox(width: 16),
              amountText,
            ],
          );
        }
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [texts, const SizedBox(height: 4), amountText],
        );
      },
    );

    final row = ConstrainedBox(
      constraints: const BoxConstraints(minHeight: 48),
      child: Padding(
        padding: padding,
        child: Row(
          children: [
            if (leading != null) ...[leading!, const SizedBox(width: 16)],
            Expanded(child: content),
          ],
        ),
      ),
    );
    // Read as one item by screen readers: title, details and amount together.
    return MergeSemantics(
      child: onTap == null ? row : InkWell(onTap: onTap, child: row),
    );
  }
}
