# Development log

## Current status (2026-12-02)

### Environment

- Windows 11. Python 3.12.10 with the backend virtual environment at `backend/.venv`. Git 2.55.0. VS Code.
- Flutter 3.50.1 (stable) and Dart 3.14.0 at `C:\flutter_windows_3.50.1-stable\flutter`; its `bin` folder is on the user PATH. Terminals opened from an app that started before the PATH change may not find `flutter`; use the full path to `flutter.bat` there.
- Android SDK at `C:\Android\Sdk`: platforms 36 and 37, build-tools 36.0.0, NDK 28.2.13676358, licences accepted. `ANDROID_HOME` and the user PATH (`platform-tools`, `cmdline-tools\latest\bin`) point to it.
- Android Studio 2026.2.2 with its bundled JDK (OpenJDK 25); its SDK location is `C:\Android\Sdk`. Emulator AVD `Medium_Phone_API_37.0` (device ID `emulator-5554`).
- Not installed: Visual Studio "Desktop development with C++" (needed for Windows builds), PostgreSQL, Docker.

### Completed

- Planning documents and decision record in `docs/`.
- Backend scaffold: `GET /health` with one passing test.
- M0 Flutter work: T-010 (project with Android and Windows targets), T-011 (app shell), T-013 (welcome screen and auth placeholders).

### Pending

- Install PostgreSQL locally (approved 2026-12-02), then backend M0 foundations T-001 – T-009 and the Dart `Money` type (T-012).
- M1 accounts (registration, login, onboarding) after the backend foundations.
- Windows desktop build and visual check once Visual Studio with the C++ workload is installed (needs owner approval).
- Proposed decisions D-08, D-13, D-14, D-16 and D-17 are still "Proposed"; they apply unless changed.

### Known issues

- The Windows target has never been built. Its responsive layout is covered only by widget tests at desktop window sizes.
- Gradle cannot install the Android NDK automatically: `sdkmanager` in cmdline-tools 23.0 is a wrapper around the new Android CLI that splits Flutter's `ndk;<version>` argument at the semicolon. Install NDK versions through Android Studio's SDK Manager.
- Memory is tight with 15.7 GB RAM: `android/gradle.properties` allows Gradle up to 8 GB (Flutter template default, unchanged). Running the emulator, Android Studio and Gradle together once exhausted memory. Run builds in the foreground and close Android Studio when not needed. An emulator started from Android Studio shuts down when Android Studio closes; `flutter emulators --launch Medium_Phone_API_37.0` starts it independently.
- `backend/requirements.txt` is unpinned (T-001).
- Before any release: replace the default Flutter launcher icon, change the `com.example.spendscope_app` application ID, and update the product name in `windows/runner/Runner.rc`.
- The light/dark theme choice is not saved between app launches (needs `core/storage`).
- Unused copies that can be deleted by the owner: the old Android SDK at `%LOCALAPPDATA%\Android\sdk` (4.3 GB), a second Flutter SDK at `%USERPROFILE%\OneDrive\Documents\flutter`, and `C:\flutter_windows_3.50.1-stable.zip`.

## 2026-11-29 – Initial scaffold

- Created the directory structure, README, CLAUDE.md and this log at `%USERPROFILE%\Projects\SpendScope`.
- Created the Python 3.12.10 virtual environment at `backend/.venv` and installed the backend dependencies listed in `requirements.txt`.
- Prepared a minimal FastAPI health endpoint and a focused test. Pytest passed (1 test) and a live Uvicorn check returned the expected health response.
- Initialized a local Git repository without a remote.
- At that time Flutter, Android Studio, the Android SDK, a JDK, PostgreSQL, Docker and Postman were not detected. No software was installed globally and no system settings were changed.

## 2026-11-30 – Architecture blueprint (documentation only)

### Repository audit findings

- Present: README.md, CLAUDE.md, DEVELOPMENT_LOG.md, `.env.example` (placeholders only), `.gitignore` (covers env files, keys, keystores, venvs, Flutter/Gradle output, local databases).
- Backend: `app/main.py` with `GET /health`, one passing test (`tests/test_health.py`), empty layer folders `api/`, `core/`, `models/`, `schemas/`, `services/`, `repositories/`, `utils/` (with `.gitkeep`). Virtual environment `backend/.venv` contains FastAPI 0.165.0, SQLAlchemy 2.1.9, Pydantic 2.14.4, pydantic-settings 2.16.3, Alembic 1.20.1, psycopg 3.3.9, Uvicorn 0.55.0, pytest 9.2.0, httpx 0.29.0.
- Frontend: `frontend/spendscope_app/` contains only `.gitkeep`. Flutter SDK has since been extracted; Android Studio is still being installed, so Flutter initialization remains pending.
- Empty placeholders: `docs/`, `scripts/`, `assets/{icons,images,screenshots}/`, `.github/workflows/`.
- Gaps: `requirements.txt` is unpinned; no settings module, database session, Alembic configuration, error handling, CI workflow or Flutter project yet. README "Development status" predates the Flutter SDK extraction.

### Documents created

- `docs/PRD.md` – product requirements; features split into MVP, Phase 2 and future enhancements.
- `docs/ARCHITECTURE.md` – modular monolith design, Flutter and FastAPI structure, auth, AI, OCR, email, reports, decisions D-01 – D-17, technical challenges.
- `docs/DATABASE.md` – entities, relationships, user isolation model, money types (`NUMERIC(19,4)`, never float).
- `docs/API_DOCUMENTATION.md` – planned `/api/v1` endpoints with request/response examples.
- `docs/SECURITY.md` – password hashing, JWT and refresh rotation, isolation, token storage, secrets, validation, privacy, AI data protection.
- `docs/FEATURE_BACKLOG.md` – milestones M0–M8, task backlog, build order, blockers.

No application code, dependencies, system settings, credentials or Git history were changed.

### Next steps

1. Review and approve the decisions in `docs/ARCHITECTURE.md` §13.
2. Start M0 backend foundations (pin dependencies, settings, database session, Alembic, tests).
3. Initialize the Flutter project after Android Studio and the Visual Studio C++ desktop workload are installed.

## 2026-11-30 – Development environment setup

- **Flutter SDK:** an already-extracted Flutter 3.50.1 SDK was found at `C:\flutter_windows_3.50.1-stable\flutter`; the archive's SHA-256 matched Google's official release manifest. The user PATH pointed at a non-existent `C:\src\flutter\bin`; that entry was replaced with the real `bin` folder. The system PATH was not changed.
- **Android SDK move:** Android Studio's setup wizard installed the SDK under `%LOCALAPPDATA%\Android\sdk`. That path contains a space, which breaks NDK tools, so the SDK was copied (not moved) to `C:\Android\Sdk` and checked file by file (paths, sizes and hashes of key binaries). Then `flutter config --android-sdk C:\Android\Sdk` was run, `ANDROID_HOME` was set for the user (`ANDROID_SDK_ROOT` is deprecated and left unset), and `platform-tools` and `cmdline-tools\latest\bin` were added to the user PATH. The owner switched Android Studio to the new location.
- **NDK:** the first Android build failed because Gradle could not install NDK 28.2.13676358 (see Known issues). The owner installed it through Android Studio's SDK Manager. The next build also installed Android SDK Platform 36 automatically under the already-accepted SDK licence.
- `flutter doctor`: all checks pass except Visual Studio. The Gradle memory setting was left unchanged.

## 2026-11-30 – M0 Flutter foundation (T-010, T-011, T-013)

- `flutter create` produced `frontend/spendscope_app` with Android and Windows targets. The default counter app built and ran on the emulator before any changes.
- **Dependencies added** (approved in D-07 and D-23): `flutter_riverpod` 3.5.0, `go_router` 18.1.4, `dio` 5.11.1. Flutter 3.50 deprecates `package:flutter/material.dart` in favour of `material_ui`; all three packages were checked to use `material_ui`, so they share the app's Material theme.
- **Structure:** feature-first, as in ARCHITECTURE §3.1. `app/` holds the app widget, routes, light/dark themes and the theme-mode provider. `core/` holds brand constants, layout breakpoints, the colour palette, the Dio client and the logo widget. `features/welcome/` and `features/auth/` hold screens.
- **Welcome screen:** logo, drawn finance illustration (no image assets or packages), tagline, heading, description, Get Started and Log in buttons, and a privacy footer. Single column on phones (max 560 px); side by side and centred from 840 px wide (max 1120 px).
- **Login and registration placeholders:** title, Back, "Back to welcome", and a message that the feature is not available yet. No input fields, so they cannot pass for working authentication.
- **Decisions made while implementing:**
  - Welcome is its own feature folder.
  - The colour palette lives in `core/theme/` so `core/` does not depend on `app/`.
  - `API_BASE_URL` is read next to the Dio client in `core/network/`.
  - An in-app light/dark switch was added; the choice is not saved yet.
  - The debug banner is hidden because it covered the theme switch.
  - The Android launcher label and Windows window title were changed to "SpendScope".
- **Verification:** `flutter analyze` reported no issues and 14 widget tests passed. The tests cover navigation, required content, layouts at phone, small-phone with 200% text and desktop sizes, both themes, tap-target size, text contrast and screen-reader labels. They also caught a layout bug (content left-aligned on wide windows), which was fixed. The app ran on `emulator-5554` with light and dark screenshots and no runtime errors.

## 2026-12-02 – M0 close-out

- **Visual fixes:** tonal buttons ("Back to welcome") now use a navy brand tint instead of a colour Flutter generated from the emerald seed. The welcome footer is split into two deliberate lines so a single word no longer wraps alone.
- **Added theme tests:** every text/background colour pair in both themes meets WCAG AA contrast (4.5:1), and tonal buttons use the brand palette.
- **Verification:** `flutter analyze` reported no issues. `flutter test` passed (18 tests). Backend `pytest` passed (1 test). The app was rebuilt and run on `emulator-5554`; screenshots in light and dark themes showed both fixes and no runtime errors.
- **Decision:** the product owner approved D-15, so India is the primary market with INR, en-IN and Asia/Kolkata defaults and the DPDP Act 2023 privacy baseline. DECISIONS.md was updated, and the D-15 wording in PRD, ARCHITECTURE, DATABASE (wording only; schema unchanged), API_DOCUMENTATION, SECURITY and FEATURE_BACKLOG.
- **Documentation:** README.md, ARCHITECTURE.md (Flutter structure, installed packages, Material library note, NDK note), FEATURE_BACKLOG.md (T-010 and T-011 done, T-013 added, blockers refreshed; milestone numbering unchanged) and the Flutter app README were updated to match the code.
- **Git:** this entry is part of the initial baseline commit, the repository's first commit.
- **Next:** install PostgreSQL locally, then backend foundations T-001 – T-009.
