import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/core/layout/app_layout.dart';

/// Page layout for forms such as login, registration and onboarding.
///
/// The form is centred and limited to [maxWidth]. On wider windows it sits in
/// a card; on phones a card would only waste width, so it does not.
class FormPage extends StatelessWidget {
  const FormPage({
    super.key,
    required this.title,
    required this.child,
    this.leading,
    this.actions,
    this.maxWidth = AppLayout.panelMaxWidth,
  });

  final String title;
  final Widget child;
  final Widget? leading;
  final List<Widget>? actions;
  final double maxWidth;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        leading: leading,
        automaticallyImplyLeading: leading != null,
        title: Text(title),
        actions: actions,
      ),
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, constraints) {
            final isCompact = constraints.maxWidth < AppLayout.compactMaxWidth;
            final content = ConstrainedBox(
              constraints: BoxConstraints(maxWidth: maxWidth),
              child: isCompact
                  ? child
                  : Card(
                      child: Padding(
                        padding: const EdgeInsets.all(32),
                        child: child,
                      ),
                    ),
            );
            return Center(
              child: SingleChildScrollView(
                padding: EdgeInsets.symmetric(
                  horizontal: AppLayout.horizontalPadding(constraints.maxWidth),
                  vertical: 24,
                ),
                child: content,
              ),
            );
          },
        ),
      ),
    );
  }
}

/// A heading and optional explanation at the top of a form.
class FormHeading extends StatelessWidget {
  const FormHeading({super.key, required this.heading, this.message});

  final String heading;
  final String? message;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Semantics(
          header: true,
          child: Text(heading, style: theme.textTheme.headlineSmall),
        ),
        if (message != null) ...[
          const SizedBox(height: 8),
          Text(
            message!,
            style: theme.textTheme.bodyMedium?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
              height: 1.5,
            ),
          ),
        ],
      ],
    );
  }
}
