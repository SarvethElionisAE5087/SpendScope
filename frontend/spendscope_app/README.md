# SpendScope Flutter app

The SpendScope client for Android and Windows, built from one Flutter codebase.

**Current scope (M0):** welcome screen, light and dark themes, responsive layout, navigation, and login and registration **placeholders**. There is no authentication, backend communication or financial data yet. The placeholders deliberately have no input fields.

## Requirements

- Flutter 3.50.1 (stable) with Dart 3.14.0
- Android: Android SDK with NDK 28.2.13676358 and an emulator or device
- Windows: Visual Studio with the "Desktop development with C++" workload

Run `flutter doctor -v` to check your setup.

If a terminal reports that `flutter` is not recognized, it is probably using an out-of-date PATH. Call the SDK directly instead, for example `& "C:\flutter_windows_3.50.1-stable\flutter\bin\flutter.bat" test` in PowerShell.

## Common commands

Run from this folder:

```powershell
flutter pub get        # install dependencies
flutter analyze        # static analysis (must report no issues)
flutter test           # widget and unit tests
flutter devices        # find the device ID
flutter run -d emulator-5554
```

Start the Android emulator with `flutter emulators --launch Medium_Phone_API_37.0`. An emulator started from Android Studio shuts down when Android Studio is closed.

### Backend address

The backend URL is set at build time. Only non-secret values may be passed this way.

```powershell
flutter run -d emulator-5554 --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

The default is `http://127.0.0.1:8000`, and the client adds `/api/v1/`. The Android emulator reaches the host computer at `10.0.2.2`. The app does not call the backend yet.

## Project structure

```
lib/
├── main.dart              starts the app inside a Riverpod ProviderScope
├── app/                   app widget, routes (go_router), light/dark themes, theme-mode state
├── core/                  shared code: brand constants, layout breakpoints, colour palette,
│                          HTTP client (Dio), shared widgets
└── features/
    ├── welcome/           welcome screen and its illustration
    └── auth/              login and registration placeholders
test/                      mirrors lib/; helpers/ has a shared app-pumping helper
```

`core/` never imports `app/` or `features/`. See `docs/ARCHITECTURE.md` §3 in the repository root for the full planned structure.

## Conventions

- **Material import:** use `package:material_ui/material_ui.dart`, not the deprecated `package:flutter/material.dart`. Before adding a package that uses Material widgets, check that it also uses `material_ui`.
- **Responsive layout:** choose layouts by available width (`core/layout/app_layout.dart`), not by platform. Compact is below 600 px and expanded from 840 px, and content is centred with a maximum width on large windows.
- **Colours:** use `Theme.of(context).colorScheme` in screens. Use the brand palette (`core/theme/app_colors.dart`) directly only for artwork that looks the same in both themes.
- **Money:** never use `double` for amounts. A `Money` type over `Decimal` is planned (backlog T-012).
- **Tests:** add or update widget tests for every screen change. `test/helpers/pump_app.dart` starts the full app at a chosen window size, text scale and system theme.
