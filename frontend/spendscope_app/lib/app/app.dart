import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/router.dart';
import 'package:spendscope_app/app/theme/app_theme.dart';
import 'package:spendscope_app/app/theme/theme_mode_controller.dart';
import 'package:spendscope_app/core/constants/brand.dart';

class SpendScopeApp extends ConsumerWidget {
  const SpendScopeApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return MaterialApp.router(
      title: Brand.name,
      // The debug banner would cover the theme switch in the top-right corner.
      debugShowCheckedModeBanner: false,
      theme: AppTheme.light,
      darkTheme: AppTheme.dark,
      themeMode: ref.watch(themeModeProvider),
      routerConfig: ref.watch(routerProvider),
    );
  }
}
