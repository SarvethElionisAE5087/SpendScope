import 'dart:math';

/// A new `Idempotency-Key` for a create request (docs/API_DOCUMENTATION.md
/// §3.6): 32 random hexadecimal characters from a secure random source.
///
/// Make one key per form, not per tap, so that retrying the same submission
/// can never create a second record.
String newIdempotencyKey() {
  final random = Random.secure();
  return List.generate(32, (_) => random.nextInt(16).toRadixString(16)).join();
}
