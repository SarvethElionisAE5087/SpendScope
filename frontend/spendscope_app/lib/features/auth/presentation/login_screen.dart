import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/features/auth/presentation/widgets/auth_placeholder_view.dart';

/// Placeholder until login is implemented (M1, T-108).
class LoginScreen extends StatelessWidget {
  const LoginScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return const AuthPlaceholderView(
      title: 'Log in',
      icon: Icons.login_rounded,
      heading: 'Welcome back',
      message:
          "Signing in isn't available yet. "
          'It is coming in an upcoming SpendScope release.',
    );
  }
}
