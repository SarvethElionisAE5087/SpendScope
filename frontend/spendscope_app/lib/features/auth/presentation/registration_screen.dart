import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/features/auth/presentation/widgets/auth_placeholder_view.dart';

/// Placeholder until registration is implemented (M1, T-108).
class RegistrationScreen extends StatelessWidget {
  const RegistrationScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return const AuthPlaceholderView(
      title: 'Create account',
      icon: Icons.person_add_alt_1_rounded,
      heading: 'Create your account',
      message:
          "Creating an account isn't available yet. "
          'It is coming in an upcoming SpendScope release.',
    );
  }
}
