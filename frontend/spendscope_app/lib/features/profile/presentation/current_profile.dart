import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'package:spendscope_app/features/auth/presentation/session_controller.dart';
import 'package:spendscope_app/features/profile/data/profile_api.dart';

/// The signed-in user's profile, for the base currency and number format.
/// Reloaded when a different user signs in.
final currentProfileProvider = FutureProvider<Profile>((ref) async {
  if (ref.watch(signedInUserIdProvider) == null) {
    throw StateError('No one is signed in.');
  }
  return ref.watch(profileApiProvider).getProfile();
});
