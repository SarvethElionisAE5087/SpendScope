# SpendScope Flutter app

The SpendScope client for Android and Windows, built from one Flutter codebase.

**Current scope (M0 and M1):** welcome screen, light and dark themes, responsive layout; registration, login, a two-step onboarding and change password, all against the backend. The refresh token is kept in secure storage and the access token in memory only. After onboarding (M2): the transaction list grouped by day with filters and search, adding and editing transactions (+ button on phones, Ctrl+N on desktops, delete with undo), and category and income-source management. Amounts use the exact `Money` type (`core/money/`).

## Requirements

- Flutter 3.50.1 (stable) with Dart 3.14.0
- Android: Android SDK with NDK 28.2.13676358 and an emulator or device
- Windows: Visual Studio with the "Desktop development with C++" workload (and its C++ ATL libraries, for `flutter_secure_storage`)
- Building on Windows (for Android or Windows): Developer Mode on (Settings → System → For developers). Flutter links plugin code with symbolic links, which Windows allows only in Developer Mode. `flutter analyze` and `flutter test` work without it.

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

The default is `http://127.0.0.1:8000`, and the client adds `/api/v1/`. The Android emulator reaches the host computer at `10.0.2.2`; debug builds allow plain HTTP to that address only (and `localhost`), release builds HTTPS only. The HTTPS rule is enforced by the app's HTTP client (`SecureConnectionInterceptor`), because Flutter's networking ignores Android's cleartext setting.

### Release builds (T-405, T-406)

- **Application ID:** `in.spendscope.app`, permanent once published on Google Play. `in` is a Kotlin keyword, so `MainActivity.kt` writes its package as ``package `in`.spendscope.app``.
- **Upload key:** create it once, keep it outside the repository and back it up. Choose the passwords yourself; never commit them or the `.jks` file:

  ```powershell
  & "C:\Program Files\Android\Android Studio\jbr\bin\keytool.exe" -genkeypair -v -keystore "$env:USERPROFILE\.android-keys\spendscope-upload.jks" -keyalg RSA -keysize 2048 -validity 10000 -alias upload
  ```

  Then copy `android/key.properties.example` to `android/key.properties` (git-ignored) and fill it in. Without that file, `flutter build apk --release` signs with the debug key: fine for trying a release build, not for Google Play.
- **Release build:**

  ```powershell
  flutter build appbundle --release --dart-define=API_BASE_URL=https://<backend host>
  ```

- **Icons:** generated from the in-app logo painter. After changing the logo, run `flutter test tool/generate_icons_test.dart` to redraw the Android launcher icons (legacy and adaptive), `windows/runner/resources/app_icon.ico` and `windows/packaging/spendscope_logo.png`.
- **Windows installer (MSIX):** settings in `msix_config` (`pubspec.yaml`); the `msix` dev tool builds it.
  1. Create your own test certificate once: `powershell -File windows\packaging\New-TestCertificate.ps1`. It asks for a password and writes `spendscope-msix-test.pfx` and `.cer` to `%USERPROFILE%\.spendscope-keys\`, outside the repository.
  2. Build and sign: `dart run msix:create --certificate-path "$env:USERPROFILE\.spendscope-keys\spendscope-msix-test.pfx" --certificate-password <your password>`. The package is `build\windows\x64\runner\Release\spendscope_app.msix`.
  3. Trust the `.cer` (for example "Local Machine > Trusted People" in `certlm.msc`), then open the `.msix` to install it.

  Never use the `msix` tool's built-in test certificate: its private key is public. Release builds talk to the backend over HTTPS, except to `127.0.0.1` or `localhost` on the same computer, so a locally installed package can use the local backend.

## Scanning receipts (T-510, T-520)

Transactions → **Scan receipt** (the scanner icon in the app bar):

- **Android:** Take photo, or Choose from gallery (the system photo picker; no storage permission). Another app's **Share → SpendScope** with an image opens the scanner too (`android:launchMode="singleTask"` and an `image/*` SEND filter in `AndroidManifest.xml`). `MainActivity` first copies the shared image into the app's private cache, and Flutter's deep-link handling is off (`flutter_deeplinking_enabled`), so a shared file's address is never taken for a route.
- **Windows:** drop an image file on the scanner, Choose image, or Paste image (Ctrl+V). The clipboard gives a BMP, which the app converts to PNG before sending.
- The image goes to `POST /receipts`; the app waits while the server reads it with Tesseract, then opens **Check receipt**: the transaction form, pre-filled, with the image and any warnings. Save calls `POST /receipts/{id}/confirm`. Nothing is saved before that.
- Photos are scaled to at most 2000 px before sending; anything that is not JPEG or PNG is converted to PNG; over 10 MB is refused in the app.
- To try it locally, the backend needs Tesseract (`TESSERACT_CMD` in the repository-root `.env`, see docs/DEPLOYMENT.md and backend `tools/scan_receipt.py`).

## Project structure

```
lib/
├── main.dart              starts the app inside a Riverpod ProviderScope
├── app/                   app widget, routes (go_router), light/dark themes, theme-mode state
├── core/                  shared code: brand constants, layout breakpoints, colour palette,
│                          HTTP clients and auth interceptor (Dio), token manager, secure
│                          token store, shared form widgets
└── features/
    ├── welcome/           welcome screen and its illustration
    ├── auth/              session state, login, registration, change password, start-up
    ├── profile/           profile API and the current profile (currency, number format)
    ├── onboarding/        two-step set-up after registration
    ├── transactions/      list, filters, add/edit/delete form
    ├── categories/        category management
    └── income_sources/    income-source management
test/                      mirrors lib/; helpers/ has the app-pumping helper, a fake backend
                           and response fixtures
```

`core/` never imports `app/` or `features/`. See `docs/ARCHITECTURE.md` §3 in the repository root for the full planned structure.

## Conventions

- **Material import:** use `package:material_ui/material_ui.dart`, not the deprecated `package:flutter/material.dart`. Before adding a package that uses Material widgets, check that it also uses `material_ui`.
- **Responsive layout:** choose layouts by available width (`core/layout/app_layout.dart`), not by platform. Compact is below 600 px and expanded from 840 px, and content is centred with a maximum width on large windows.
- **Colours:** use `Theme.of(context).colorScheme` in screens. Use the brand palette (`core/theme/app_colors.dart`) directly only for artwork that looks the same in both themes.
- **Money:** never use `double` for amounts. A `Money` type over `Decimal` is planned (backlog T-012).
- **Tests:** add or update widget tests for every screen change. `test/helpers/pump_app.dart` starts the full app at a chosen window size, text scale and system theme, with a `FakeBackend` instead of the network and an in-memory token store instead of secure storage.
- **Tokens and secrets:** never log tokens, passwords or response bodies, and never store tokens anywhere but `TokenStore`.
