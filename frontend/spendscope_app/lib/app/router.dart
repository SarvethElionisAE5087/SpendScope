import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'package:spendscope_app/app/routes.dart';
import 'package:spendscope_app/features/auth/presentation/login_screen.dart';
import 'package:spendscope_app/features/auth/presentation/registration_screen.dart';
import 'package:spendscope_app/features/welcome/presentation/welcome_screen.dart';

final routerProvider = Provider<GoRouter>((ref) {
  final router = GoRouter(
    initialLocation: AppRoutes.welcome,
    routes: [
      GoRoute(
        path: AppRoutes.welcome,
        builder: (context, state) => const WelcomeScreen(),
        // Nested so that Welcome stays underneath and Back returns to it.
        routes: [
          GoRoute(
            path: 'login',
            builder: (context, state) => const LoginScreen(),
          ),
          GoRoute(
            path: 'register',
            builder: (context, state) => const RegistrationScreen(),
          ),
        ],
      ),
    ],
  );
  ref.onDispose(router.dispose);
  return router;
});
