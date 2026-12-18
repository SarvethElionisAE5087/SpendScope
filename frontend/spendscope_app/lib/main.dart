import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'package:spendscope_app/app/app.dart';

void main() {
  registerFontLicence();
  runApp(const ProviderScope(child: SpendScopeApp()));
}

/// Inter is bundled in assets/fonts (no font is fetched over the network); its
/// SIL Open Font License must travel with it, and appears among the app's
/// licences next to those of its packages.
void registerFontLicence() {
  LicenseRegistry.addLicense(() async* {
    yield LicenseEntryWithLineBreaks(const [
      'Inter',
    ], await rootBundle.loadString('assets/fonts/Inter-OFL.txt'));
  });
}
