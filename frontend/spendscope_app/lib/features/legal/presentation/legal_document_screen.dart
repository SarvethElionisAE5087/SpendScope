import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/core/widgets/markdown_text.dart';

/// The two documents users accept (T-407, T-409). The text is bundled with
/// the app from docs/legal, so it can be read before signing in and offline.
enum LegalDocument {
  terms('Terms of Use', 'assets/legal/TERMS_OF_USE.md', AppRoutes.terms),
  privacy(
    'Privacy Notice',
    'assets/legal/PRIVACY_NOTICE.md',
    AppRoutes.privacy,
  );

  const LegalDocument(this.title, this.asset, this.route);

  final String title;
  final String asset;
  final String route;

  /// The document a relative link such as `PRIVACY_NOTICE.md` points to.
  static LegalDocument? forLink(String target) => switch (target) {
    'TERMS_OF_USE.md' => terms,
    'PRIVACY_NOTICE.md' => privacy,
    _ => null,
  };
}

class LegalDocumentScreen extends StatefulWidget {
  const LegalDocumentScreen({super.key, required this.document});

  final LegalDocument document;

  @override
  State<LegalDocumentScreen> createState() => _LegalDocumentScreenState();
}

class _LegalDocumentScreenState extends State<LegalDocumentScreen> {
  // Not cached: two small files, read only when opened.
  late final Future<String> _text = DefaultAssetBundle.of(context)
      .loadString(widget.document.asset, cache: false);

  void _back() => context.canPop() ? context.pop() : context.go(AppRoutes.home);

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        leading: BackButton(onPressed: _back),
        title: Text(widget.document.title),
      ),
      body: Align(
        alignment: Alignment.topCenter,
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 720),
          child: FutureBuilder<String>(
            future: _text,
            builder: (context, snapshot) {
              final text = snapshot.data;
              if (text == null) {
                return const Center(child: CircularProgressIndicator());
              }
              return ListView(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 32),
                children: [
                  MarkdownText(
                    // The app bar already shows the title.
                    text.replaceFirst(RegExp(r'^# .*\n'), ''),
                    onLink: (target) {
                      final linked = LegalDocument.forLink(target);
                      if (linked != null) {
                        context.push(linked.route);
                      }
                    },
                  ),
                ],
              );
            },
          ),
        ),
      ),
    );
  }
}
