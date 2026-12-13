import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/router.dart';
import 'package:spendscope_app/app/theme/app_theme.dart';
import 'package:spendscope_app/app/theme/theme_mode_controller.dart';
import 'package:spendscope_app/core/constants/brand.dart';
import 'package:spendscope_app/features/auth/presentation/session_controller.dart';
import 'package:spendscope_app/features/receipts/presentation/shared_image_listener.dart';

class SpendScopeApp extends ConsumerStatefulWidget {
  const SpendScopeApp({super.key});

  @override
  ConsumerState<SpendScopeApp> createState() => _SpendScopeAppState();
}

class _SpendScopeAppState extends ConsumerState<SpendScopeApp> {
  final _messenger = GlobalKey<ScaffoldMessengerState>();

  @override
  Widget build(BuildContext context) {
    // Explains a sign-out the user did not ask for, such as an expired
    // session, on whichever screen the router shows next.
    ref.listen(sessionControllerProvider, (_, next) {
      if (next case SignedOut(:final notice?)) {
        _messenger.currentState?.showSnackBar(SnackBar(content: Text(notice)));
      }
    });

    return MaterialApp.router(
      title: Brand.name,
      scaffoldMessengerKey: _messenger,
      // The debug banner would cover the theme switch in the top-right corner.
      debugShowCheckedModeBanner: false,
      theme: AppTheme.light,
      darkTheme: AppTheme.dark,
      themeMode: ref.watch(themeModeProvider),
      routerConfig: ref.watch(routerProvider),
      // Images shared to SpendScope (Android) are noticed on any screen.
      builder: (context, child) =>
          SharedImageListener(child: child ?? const SizedBox.shrink()),
    );
  }
}
