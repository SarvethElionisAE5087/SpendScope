# Development log

## Current status (2026-12-04)

### Environment

- Windows 11. Python 3.12.10 with the backend virtual environment at `backend/.venv`. Git 2.55.0. VS Code.
- Flutter 3.50.1 (stable) and Dart 3.14.0 at `C:\flutter_windows_3.50.1-stable\flutter`; its `bin` folder is on the user PATH. Terminals opened from an app that started before the PATH change may not find `flutter`; use the full path to `flutter.bat` there.
- Android SDK at `C:\Android\Sdk`: platforms 36 and 37, build-tools 36.0.0, NDK 28.2.13676358, licences accepted. `ANDROID_HOME` and the user PATH (`platform-tools`, `cmdline-tools\latest\bin`) point to it.
- Android Studio 2026.2.2 with its bundled JDK (OpenJDK 25); its SDK location is `C:\Android\Sdk`. Emulator AVD `Medium_Phone_API_37.0` (device ID `emulator-5554`).
- PostgreSQL 18.7 (EDB binaries) at `C:\PostgreSQL\18`, data in `C:\PostgreSQL\18\data`, `bin` on the user PATH. Listens on localhost only, port 5432, SCRAM password authentication, UTF-8 with the built-in `C.UTF-8` locale. Role `spendscope` (login only, not superuser) owns the databases `spendscope` and `spendscope_test`. Passwords are in `%APPDATA%\postgresql\pgpass.conf` (read automatically by `psql` and the driver) and in the repository's `.env` (ignored by Git).
- Git: `main` is the default branch; work happens on feature branches.
- Visual Studio Build Tools with "Desktop development with C++" and the C++ ATL libraries (installed by the owner 2026-12-04); Windows Developer Mode on. Not installed: Docker.

### Completed

- Planning documents and decision record in `docs/`; all decisions except the deferred providers (D-09 – D-12) are approved.
- M0 Flutter work: T-010 (project with Android and Windows targets), T-011 (app shell), T-013 (welcome screen and auth placeholders).
- M0 backend work: T-001 – T-007 and T-009 (merged into `main` 2026-12-02).
- M1, merged into `main` on 2026-12-02 and verified on the Android emulator: `users` table, migration `0001_users` and the test user factory (commit `edbbf4b`). T-101 account tables (`ef33cf4`), T-102 password hashing with the common-password list (`f6b853b`), T-103/T-104 authentication endpoints and route protection (`edfbfa2`), the consent record (migration `0003`, `26bfd36`), T-105 rate limiting (`ff0919f`), T-106 `/users/me` and profile endpoints (`f8a8308`), T-107 default categories (migration `0004`, `4a88c6e`), and T-108 – T-110 Flutter sign-in, onboarding and change password (`d593b73`) are done.
- M2 on `feature/m2-tracking`: the form-error fix (`e2675ae`), T-201 categories and T-202 income sources (migration `0005`, `745c3a9`), and T-203 transactions table (migration `0006`, `8e85a18`), T-204 transactions API (`33ee4d0`), T-205 isolation tests (`4ceadea`), and T-012 with the M2 screens (`e1cb080`). M2 was checked on Android and Windows and merged into `main` on 2026-12-04.
- M3 complete (T-301 – T-306), verified on Android and Windows, merged into `main` (`5236c7a`).
- M4: T-304, T-401, T-402 backend (`1bfb8c8`), Phase 2 scope docs (`79c67db`); T-401/T-402 Flutter screens (`8f4c9ec`); T-409 drafts (`5da221a`); 18+ confirmation, deleted-item purge, filled-in documents and T-407 screens (`fa40d56`, `cdd166c`, `7f1d356`); T-405 and T-406 (`2ff06a4`, `07a6e5a`); MSIX tool, T-403 and T-408 (`99a4a43`, `43349aa`). Merged into `main` (`1940481`) and pushed on 2026-12-08, after the signed Android bundle was verified.
- T-404 hosting scaffolding: backend (`bcd715a`) and docs (`ccf3580`), merged into `main` (`ed3b0fa`) and pushed on 2026-12-08. The live Azure deployment waits until after M5, so M5's new migrations are built and tested locally first (owner's decision, 2026-12-08).
- M5A (receipt scanning) on `feature/m5-ocr-ai`, branched from `main` at `ed3b0fa`: T-508 done.

### Pending

- CI (T-008) once a GitHub remote exists, and the Dart `Money` type (T-012).
- Write the terms of use and privacy notice (backlog **T-409**, M4). Registration records consent to version `draft-2026-12`, so the documents must exist, and the version must name them, before anyone outside the team signs up (DPDP Act).
- Onboarding steps for income sources (the T-202 endpoints exist; the Flutter step can come with T-208) and a first budget (T-301).

### Known issues

- `desktop_drop` 0.8.4 applies the Kotlin Gradle Plugin; a future Flutter release will refuse to build it. Upgrade to 0.9 when `file_picker` moves to `cross_file` 0.4 (2026-12-08).

- The Windows and Android launcher icons are still Flutter's default (replace before release, with the application ID).
- Gradle cannot install the Android NDK automatically: `sdkmanager` in cmdline-tools 23.0 is a wrapper around the new Android CLI that splits Flutter's `ndk;<version>` argument at the semicolon. Install NDK versions through Android Studio's SDK Manager.
- Memory is tight with 15.7 GB RAM: `android/gradle.properties` allows Gradle up to 8 GB (Flutter template default, unchanged). Running the emulator, Android Studio and Gradle together once exhausted memory. Run builds in the foreground and close Android Studio when not needed. An emulator started from Android Studio shuts down when Android Studio closes; `flutter emulators --launch Medium_Phone_API_37.0` starts it independently.
- Python runtime dependencies are pinned, but their own dependencies are not locked yet (consider `pip-tools` before deployment).
- Before any release: replace the default Flutter launcher icon, change the `com.example.spendscope_app` application ID, and update the product name in `windows/runner/Runner.rc`.
- The light/dark theme choice is not saved between app launches (needs a preferences store).
- Windows builds with plugins need Developer Mode (symbolic links); it is on since 2026-12-04. Android builds did not need it.
- Scripted UI checks on Windows: .NET `SendKeys` sends key events without scan codes, which Flutter's shortcuts do not recognise (Ctrl+N seemed broken). `keybd_event` with real scan codes works, as does a physical keyboard.
- The "Expense added" message briefly covers the + button on phones (it belongs to the outer navigation scaffold). Cosmetic; fix with M3.
- Unused copies that can be deleted by the owner: the old Android SDK at `%LOCALAPPDATA%\Android\sdk` (4.3 GB), a second Flutter SDK at `%USERPROFILE%\OneDrive\Documents\flutter`, `C:\flutter_windows_3.50.1-stable.zip`, and `%USERPROFILE%\Downloads\postgresql-18.7-2-windows-x64-binaries.zip` (already extracted).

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

## 2026-12-02 – Decisions and Git workflow

- The product owner approved D-08 (job process with PostgreSQL as the queue), D-13 (real PostgreSQL for tests), D-14 (MVP scope), D-16 (no Row-Level Security in the MVP) and D-17 (separate goal contributions table) unchanged. DECISIONS.md and ARCHITECTURE.md §13 were updated.
- Renamed the default branch `master` to `main`. Backend foundation work is on `feature/m0-backend-foundation`. Commits need the owner's approval.

## 2026-12-02 – Local PostgreSQL setup

- **Source:** the owner downloaded the official EDB binaries ZIP (`postgresql-18.7-2-windows-x64-binaries.zip`). The extracted copy matched the ZIP (20,720 files, 970 MB). Key executables are signed by EnterpriseDB Corporation and report version 18.7.
- **Location:** moved from `%USERPROFILE%\OneDrive\Documents\pgsql` to `C:\PostgreSQL\18`; a live database must not sit in a OneDrive-synced folder. Added `C:\PostgreSQL\18\bin` to the user PATH; the system PATH was not changed.
- **Passwords:** two random passwords were generated with Python's `secrets` module, one for the `postgres` superuser and one for the `spendscope` role. They were never printed or passed on a command line. Both are in `%APPDATA%\postgresql\pgpass.conf`. The app role's password is also in the repository's `.env` (ignored by Git). `initdb` received the superuser password through a temporary file that was deleted immediately.
- **Cluster:** `initdb -E UTF8 --locale-provider=builtin --builtin-locale=C.UTF-8 --locale=C -A scram-sha-256`. Data checksums are on. `pg_hba.conf` requires SCRAM passwords for local connections only.
- **Configuration:** `postgresql.conf` got `listen_addresses = 'localhost'`, `port = 5432`, `password_encryption = scram-sha-256` and `logging_collector = on` (logs in `data\log`). The server listens on 127.0.0.1 and ::1 only.
- **Data folder permissions:** the inherited permissions on `C:\PostgreSQL\18\data` included "Everyone: delete subfolders and files". They were replaced with full control for SYSTEM, Administrators, the owner's account and NETWORK SERVICE (the account the Windows service will run as).
- **Databases:** role `spendscope` (LOGIN; not superuser; cannot create databases or roles) owns the databases `spendscope` and `spendscope_test`. A wrong password is rejected, and logins as `spendscope` work through `pgpass.conf`.
- **Windows service (pending, needs administrator rights).** The server currently runs as a normal process started by `pg_ctl`. To make it a service that starts with Windows, run these in **PowerShell as administrator**:

  ```powershell
  & "C:\PostgreSQL\18\bin\pg_ctl.exe" stop -D "C:\PostgreSQL\18\data" -m fast
  & "C:\PostgreSQL\18\bin\pg_ctl.exe" register -N "postgresql-x64-18" -U "NT AUTHORITY\NetworkService" -D "C:\PostgreSQL\18\data" -S auto
  Start-Service postgresql-x64-18
  Get-Service postgresql-x64-18
  & "C:\PostgreSQL\18\bin\pg_isready.exe" -h localhost
  ```

  The service runs as NETWORK SERVICE, a low-privilege built-in account, rather than the all-powerful LocalSystem.

- **Service registration result:** the owner ran these commands at 16:13. The service was registered (automatic start, NETWORK SERVICE), but the first start failed with "Access is denied" (System log event 7000). Cause: moving the folder out of OneDrive kept the OneDrive profile permissions (SYSTEM, Administrators and the owner only), so NETWORK SERVICE could not run `pg_ctl.exe`. Fix: `C:\PostgreSQL\18` now has explicit permissions: full control for SYSTEM, Administrators and the owner; read and execute for Users and NETWORK SERVICE. The "Everyone: delete" entry was removed; the data folder keeps its own permissions. The service then needs one more start, either `Start-Service postgresql-x64-18` as administrator or a reboot (it starts automatically).

## 2026-12-02 – M0 backend foundations (T-001 – T-007, T-009)

- **T-001:** `requirements.txt` holds pinned runtime dependencies. The new `requirements-dev.txt` holds pytest and httpx, moved out of the runtime list, plus ruff 0.17.6 and mypy 2.4.1, installed with owner approval. `httpx2` 2.17.0 was added with owner approval because Starlette 1.10 deprecates `httpx` for its test client. Before installing it, its PyPI metadata was checked: pydantic organisation, published by a Starlette maintainer. `pydantic` and `python-dotenv` are now listed explicitly because the code uses them directly.
- **T-002:** `app/core/config.py`. Settings come from environment variables and the repository-root `.env`. Database URLs and `JWT_SECRET` are `SecretStr`. Outside development, a placeholder or short `JWT_SECRET` is refused. URLs must use `postgresql+psycopg://`. `.env.example` gained `ENVIRONMENT`, `LOG_LEVEL` and `TEST_DATABASE_URL`.
- **T-003:** `app/core/database.py`: engine with pre-ping, a 5 s connect timeout and UTC sessions; the `get_db` dependency (never commits); `check_database`.
- **T-004:** Alembic. `alembic/env.py` reads the URL from settings, never from `alembic.ini`. The constraint naming convention is in `app/models/base.py`. Files are named `<rev-id>_<slug>.py`. No migrations yet.
- **T-005:** `app/core/errors.py` returns RFC 9457 problem+json for domain errors, validation errors (field names only, no echoed input), unknown routes, wrong methods and unexpected errors (generic message). `app/core/logging.py` provides JSON logs with request IDs, redaction of sensitive fields, emails and bearer tokens, a request summary without query strings, and turns off Uvicorn's access log and httpx's per-request INFO log.
- **T-006:** `app/api/v1/` router with `GET /api/v1/health/ready` (database check, 503 problem when unreachable); `GET /health` unchanged. `main.py` is now an app factory; interactive docs are off when `ENVIRONMENT=production`.
- **T-007:** `tests/conftest.py` and `tests/support.py`. Migrations are applied once to `spendscope_test`, each test runs in a transaction that is always rolled back (commits become savepoints), and a `client` fixture is provided. Tests refuse any test URL that is not a separate `*_test` database. The user factory waits for the `users` table (T-101).
- **T-009:** ruff (lint, including the bandit security rules, and formatting) and mypy (strict, with the pydantic plugin) are configured in `backend/pyproject.toml`.
- **Commits:** `2f7300a` (decision approvals) and `9ef4937` (backend foundations and docs) on `feature/m0-backend-foundation`, fast-forwarded into `main`. The owner started the `postgresql-x64-18` service and confirmed it is running.
- **Verification:** `pytest` passed (31 tests, 4 of them integration tests against `spendscope_test`). `ruff format --check` and `ruff check` report no issues. `mypy` (strict) reports no issues in 24 files. Against the development database, `GET /api/v1/health/ready` returned 200, and `alembic current` and `alembic check` succeeded.

## 2026-12-02 – M1 start: users table (part of T-101) and user factory (T-007)

Branch `feature/m1-accounts`, created from `main` at `9ef4937`. Not committed yet.

- **IDs:** `app/utils/ids.py` generates UUIDv7 IDs (decision D-03). Python 3.12 has no `uuid.uuid7` (it arrives in 3.14), so the RFC 9562 layout is built directly: 48-bit millisecond timestamp, version and variant bits, 74 random bits. Time-ordered IDs keep index inserts fast and remain unguessable, but they reveal roughly when a row was created.
- **Model base:** every `datetime` column maps to `TIMESTAMPTZ`. `TimestampMixin` adds `created_at` and `updated_at` (database default `now()`; `updated_at` also refreshed by the ORM on update), placed last in each table.
- **`users` table** (`app/models/user.py`): exactly the columns in DATABASE.md §4.1, with a unique index `users_email_lower_uq` on `lower(email)`. Password hashing is not implemented yet (T-102).
- **Migration `0001_users`:** autogenerated, reviewed by hand and applied to the development database. `alembic check` reports no drift. Migrations are now added per feature (DATABASE.md §7 updated).
- **T-007 user factory:** `tests/factories.py` (`make_user`) and the `user_factory` fixture create valid users with unique emails inside the test's rolled-back session. They use a placeholder password hash that can never match a password, until T-102.
- **Tests added:** UUIDv7 format, ordering and uniqueness; user defaults; database-set UTC timestamps; case-insensitive email uniqueness; NOT NULL columns; and a migration round trip (all downgrades, then all upgrades, inside a rolled-back transaction).
- **Verification:** `pytest` passed (43 tests). `ruff format --check`, `ruff check` and `mypy --strict` (30 files) are clean, and `alembic check` reports no drift.

## 2026-12-02 – M1: account tables (T-101) and password hashing (T-102)

- **Git:** the users-table work was committed as `edbbf4b` on `feature/m1-accounts`. The merged branch `feature/m0-backend-foundation` was deleted (safe delete).
- **Dependency:** `argon2-cffi` 25.1.0 was installed and pinned in `requirements.txt`, with owner approval; it pulls in `argon2-cffi-bindings`, `cffi` and `pycparser`. Its package metadata names its maintainer, Hynek Schlawack, as author.
- **T-101 tables**, exactly as in DATABASE.md, in migration `0002_account_tables` (autogenerated, reviewed by hand, applied to the development database):
  - `user_financial_profiles` (§4.2): one per user. India defaults (INR, Asia/Kolkata, en-IN) are database defaults. CHECK constraints on `employment_type` and `household_size`. AI assistant off by default.
  - `notification_preferences` (§4.13): one per user. Report and marketing emails are opt-in.
  - `refresh_tokens` (§4.3): stores only the SHA-256 hash (unique), `family_id` for reuse detection, and an index on `(user_id, family_id)`.
  - All three reference `users(id)` with `ON DELETE CASCADE`. Rows are not created yet: registration (T-103) creates the profile and preferences.
- **T-102** (`app/core/security.py`):
  - Argon2id with explicit parameters (64 MiB, t=3, p=1), stored in PHC format.
  - NFKC normalisation before hashing and verifying.
  - `verify_password` never raises; corrupted hashes count as a mismatch.
  - `password_needs_rehash` lets login upgrade hashes after parameter changes.
  - `verify_dummy_password` makes "unknown email" take as long as a real login.
  - `check_password_policy`: 10–128 characters after normalisation, any characters, no composition rules.
  - One hash takes about 0.2 s on this PC; tune on the production host.
- **Still open in T-102:** the check against the ~100k most common or breached passwords. It needs a word list from an approved source, or a decision on the Have I Been Pwned range API.
- **Test user factory:** users now get a real Argon2id hash of a shared `TEST_PASSWORD`, computed once per test run, so later login tests can sign in as them.
- **Test speed:** the "database unreachable" test now uses a 1 s connect timeout; Windows retries refused connections until the timeout. The suite went from 7.7 s to 3.7 s.
- **Verification:** `pytest` passed (74 tests). `ruff format --check`, `ruff check`, `mypy --strict` (36 files) and `alembic check` are clean. The migration round-trip test covers `0002`.

## 2026-12-02 – T-102 completed: common-password list

- T-101 and the first part of T-102 were committed as `ef33cf4`.
- **List:** SecLists `Passwords/Common-Credentials/Pwdb_top-100000.txt`, downloaded with owner approval from the official repository at commit `c4a05c4`. The repository licence was confirmed as MIT. Stored as `backend/app/data/common_passwords_top_100000.txt` with `SecLists-LICENSE.txt` and a README recording source, commit, SHA-256 and size. SecLists' own list was chosen over the NCSC and xato lists in the same folder, because those come from other publishers with their own terms.
- **Integrity:** `.gitattributes` turns off line-ending conversion for `backend/app/data/*.txt`, and a test checks the file's SHA-256.
- **Matching:** only entries of 10 or more characters are loaded, because shorter ones already fail the length rule. That leaves 9,084 distinct entries, loaded on first use. Comparison ignores case and Unicode form, so `QWERTYUIOP` and full-width variants are rejected too. Two older tests used repeated-letter passwords, which the list now rejects, and were updated.
- **Verification:** `pytest` passed (80 tests); ruff and `mypy --strict` are clean.

## 2026-12-02 – T-103 authentication endpoints (and T-104)

- T-102 was completed and committed as `f6b853b`.
- **Dependency:** `pyjwt` 2.15.1 was added to `requirements.txt` for signed JWT access tokens (decision D-05), because hand-written JWT validation is a common source of security bugs. Its metadata names its long-time maintainer, José Padilla; it has no further dependencies.
- **Endpoints** (`app/api/v1/auth.py`): `POST /api/v1/auth/register`, `/login`, `/refresh`, `/logout` and `/logout-all`, as in API_DOCUMENTATION.md §3.1–3.3a. All auth responses send `Cache-Control: no-store`.
- **Layers:**
  - Routes are thin.
  - `services/auth_service.py` holds the rules and owns commits.
  - `repositories/user_repository.py` and `refresh_token_repository.py` do the data access.
  - Tokens are in `core/security.py`.
  - `api/deps.py` provides `DbSession` and `CurrentAuth`.
- **Register:** checks the password policy and case-insensitive email uniqueness, then creates the user, empty profile and default notification preferences, and starts a session. A race with the same email returns `409 email_taken` via the unique index.
- **Login:** gives the same `401 invalid_credentials` for unknown email, wrong password, disabled account and pending deletion, with a dummy hash for unknown emails. Outdated hashes are upgraded. Each login is a new session.
- **Refresh:** rotation with reuse detection, which revokes the session (`401 token_reused`). The token row is locked so concurrent refreshes cannot both succeed. Sessions extend by up to 30 days per refresh, capped at 90 days from login.
- **Logout:** revokes the current session; logout-all revokes every session. Both need an access token.
- **T-104 done along the way:** `get_auth_context` verifies the access token (HS256 only, all claims, issuer, audience, type, 30 s skew) and that the user may still sign in. `tests/test_route_protection.py` lists every route, including those in included routers (via FastAPI's `iter_route_contexts`, since FastAPI 0.165 keeps included routers as `_IncludedRouter` objects), and requires `401` from everything not on the public allowlist.
- **Bug found by the tests and fixed:** creating a user together with its profile and preferences failed with a foreign-key violation. SQLAlchemy inserted the child rows first because the models have no ORM relationships. `add_with_defaults` now flushes the user row first.
- **Open question:** the API takes `accepted_terms_version` at registration, but DATABASE.md has no column to record it, so it is validated and not stored. Recording consent (DPDP Act) needs a decision, for example `users.terms_version` and `users.terms_accepted_at`.
- **Not yet done:** rate limiting (T-105), so the API must not be exposed outside development; JWT key rotation (`kid`).
- **Verification:** `pytest` passed (136 tests, 56 of them new auth tests, no warnings). `ruff format --check`, `ruff check`, `mypy --strict` (51 files) and `alembic check` are clean.

## 2026-12-02 – Consent record (migration 0003) and T-105 rate limiting

- T-103/T-104 were committed as `edfbfa2`.
- **Consent record (owner decision, DPDP Act):**
  - `users.terms_version` (varchar(20)) and `users.terms_accepted_at` (timestamptz), both NOT NULL, were added in migration `0003_users_terms_consent`. DATABASE.md §4.1 was updated.
  - Registration stores the accepted version with the server's time of acceptance.
  - The migration deliberately has no default or backfill, so it fails on a database with users lacking consent instead of inventing it. A test proves this: downgrade to 0002, insert a user, upgrade fails, roll back. Both databases had no users, and 0003 was applied to the development database.
- **T-105** (`app/core/rate_limit.py`, used in `app/api/v1/auth.py`):
  - **Login:** five failed attempts per minute per IP and email, then a lockout that doubles each time (60 s up to 60 min). Checked before the password; a successful login clears the count.
  - **Registration:** three attempts per minute per IP; rejected attempts count, malformed ones do not.
  - **Responses:** `429 rate_limited` with `Retry-After`.
  - **Storage:** in memory per process, as SECURITY.md allows for the MVP. It must move to shared storage before more than one process is run. Keys are capped at 100,000 per limiter, and logs never include the email or IP.
  - **Client IP:** taken from the connection. For a reverse proxy, Uvicorn's `--proxy-headers` setting is documented; `X-Forwarded-For` is never read directly.
- **Tests added:** unit tests with a fake clock (windows, doubling lockouts up to the cap, reset on success, forgetting after a day, memory bound) and integration tests through the endpoints (per IP and email, case variants, other IPs unaffected, successes never limited). The limiters are reset before every test.
- **Verification:** `pytest` passed (162 tests). `ruff format --check`, `ruff check`, `mypy --strict` (54 files) and `alembic check` are clean.

## 2026-12-02 – T-106 `/users/me` and profile endpoints

- The consent record and T-105 were committed as `26bfd36` and `ff0919f`.
- **Endpoints** (`app/api/v1/users.py`, `app/services/user_service.py`): `GET`/`PATCH /api/v1/users/me` (account, profile and onboarding state; display name), `GET`/`PATCH /api/v1/users/me/profile` (partial update, `null` clears an optional field) and `POST /api/v1/users/me/onboarding/complete` (idempotent). See API_DOCUMENTATION.md §3.4–3.5.
- **`get_current_user` / `CurrentUser`** in `app/api/deps.py` returns the authenticated user. The `users` router applies it at router level, so a route added there later is protected even if it does not ask for the user.
- **Validation** (`app/schemas/common.py`, shared field types): currency and country codes are upper-cased before the format check (Pydantic's `StringConstraints` checks its pattern before `to_upper`, which rejected `inr`), and only ASCII is accepted because some other letters upper-case to A–Z. Time zones are checked against the IANA list; `tzdata` (already installed as a dependency of psycopg) is now pinned because Windows has no system time zone database. `ai_assistant_enabled` is not editable here; it waits for the AI consent flow.
- **Missing profile:** registration always creates one, but a missing row is created with the defaults instead of failing. The insert uses `ON CONFLICT DO NOTHING`, so two simultaneous requests cannot clash.
- **Tests** (`tests/test_users_me.py`): defaults, partial updates, clearing, every validation rule, idempotent onboarding, two users isolated from each other, the repair never overwriting an existing profile, router-level authentication, and the schema's employment types matching the database constraint.
- **Verification:** `pytest` passed (204 tests). `ruff format --check`, `ruff check`, `mypy --strict` (59 files) and `alembic check` are clean.

## 2026-12-02 – T-107 default categories

- T-106 was committed as `f8a8308`.
- **Table:** `categories` (DATABASE.md §4.6) was added in migration `0004_categories`, moved forward from M2 because registration needs it. It has the same-owner rules from DATABASE.md §3: `UNIQUE (user_id, id)` and a composite foreign key so a sub-category's parent belongs to the same user. Names are unique per user and kind, ignoring case, among categories that are not deleted (partial index on `lower(name)`). CHECK constraints cover `kind`, `color` (`#RRGGBB` in upper case) and a category being its own parent. Applied to the development database (it had no users).
- **Seeding** (`app/services/category_service.py`, called from `auth_service.register`): each new account gets its own copy (D-04) of the 18 expense and 7 income categories listed in DATABASE.md, in the same transaction as the account, with `is_default = true` and the documented order. The Material icon names and colours were chosen for this commit (Groceries uses the `shopping_cart` / `#4CAF50` pair from the API examples) and are easy to change.
- **Tests:** `tests/test_categories.py` (defaults, unique names ignoring case, per kind and per user, a deleted category freeing its name, CHECK constraints, same-owner parent, cascade on user deletion) and `tests/test_default_categories.py` (the code matches the list in DATABASE.md, well-formed icons and colours, registration creates all 25, separate copies per user, no categories from rejected registrations).
- **Verification:** `pytest` passed (225 tests). `ruff format --check`, `ruff check`, `mypy --strict` (64 files) and `alembic check` are clean.

## 2026-12-02 – T-108 – T-110: Flutter sign-in, onboarding and change password

- T-107 was committed as `4a88c6e`.
- **New dependency:** `flutter_secure_storage` 11.2.0 (owner-approved), the app's first plugin. `flutter pub add` warned that building with plugins on Windows needs Developer Mode (symbolic links). `flutter analyze` and `flutter test` work without it; building the app does not. Version 11 removed the "encrypted shared preferences" option that SECURITY.md §5 named; its only Android storage, AES-GCM with a Keystore-protected key, meets the same goal, and SECURITY.md was updated.
- **T-108** (Flutter):
  - `core/storage/token_store.dart` keeps the refresh token in secure storage. `core/auth/token_manager.dart` keeps the access token in memory and refreshes with one shared request at a time.
  - `core/network/auth_interceptor.dart` sends the access token and, on a `401`, refreshes once and repeats the request once. `core/network/api_exception.dart` turns problem responses into messages safe to show.
  - `SessionController` restores the saved session at start-up (Try again or log out when offline) and signs the user out with a notice when the session ends elsewhere. `redirectFor` in `app/router.dart` guards every screen.
  - Login and registration replace the M0 placeholders: validation before sending, server field errors on the right field, rate-limit waits, a show/hide password button, autofill hints, and consent to the terms (version `draft-2026-12`).
- **Android:** `INTERNET` permission for release builds; `allowBackup="false"` plus data-extraction rules so tokens never leave the device; a debug-only network security config allowing plain HTTP to `10.0.2.2`, `localhost` and `127.0.0.1`.
- **T-109:** onboarding in two steps. (1) Currency, number format and time zone, pre-filled from the profile (INR, India, Asia/Kolkata). (2) Optional occupation, employment type, household size and goals, with Skip; only filled-in fields are sent. Finishing calls `/users/me/onboarding/complete` and opens the dashboard, which is a placeholder until M2. The PRD's income-source and first-budget steps wait for T-202 and T-301.
- **T-110:** `POST /api/v1/auth/change-password` checks the current password, applies the password policy, rejects the current password as the new one, revokes every other session and keeps this one. Wrong current passwords count towards a per-account lockout (5 per minute, then 60 s doubling to 60 min), so a stolen access token cannot be used to guess the password. A wrong current password returns `422 wrong_password`, not `401`, so the app does not treat it as an expired session. The change is logged with the user ID only. The Flutter screen is under the dashboard's account menu.
- **Fixes found by tests:**
  - **Lost cache header:** the `204` auth routes returned their own `Response` object, which dropped the `Cache-Control: no-store` header set by a dependency. They now return `None`; a regression test covers logout and logout-all.
  - **Onboarding screen:** two Flutter crashes in the new code. The progress bar was given a text accessibility value where a number is required, and the profile retry button called `setState` with a closure returning a Future.
- **Tests:** Flutter 80 (unit tests for errors, token refresh and the interceptor; router guard; widget tests for login, registration, session restore and logout, onboarding and change password; accessibility checks in both themes). Backend 241 (`tests/test_auth_change_password.py` and the logout cache test).
- **Verification:** `flutter analyze` no issues; `dart format` clean; `flutter test` 80 passed. Backend: `pytest` 241 passed; `ruff format --check`, `ruff check`, `mypy --strict` (65 files) and `alembic check` clean. Not yet run on the emulator: building needs Developer Mode.

## 2026-12-02 – M1 merged and verified on the Android emulator

- T-108 – T-110 committed as `d593b73`. The first attempt wrote the commit message with a UTF-8 byte-order mark (Windows PowerShell 5.1 `Out-File -Encoding utf8`); the unpushed commit was amended with the same files and an ASCII message. Commit messages are now written without a BOM.
- `feature/m1-accounts` fast-forwarded into `main` (as M0 was) and deleted.
- **Emulator run** (debug APK with `API_BASE_URL=http://10.0.2.2:8000`, backend on `127.0.0.1:8000`, `Medium_Phone_API_37.0` in portrait):
  - **Build:** Developer Mode was not needed for the Android build. Gradle installed CMake 3.22.1 into `C:\Android\Sdk` by itself, under the SDK licence already accepted.
  - **Steps:** welcome, empty-form validation, registration, both onboarding steps, dashboard, restart with the saved session, change password, logout, the old password refused, the new password accepted.
  - **Database after the run:** consent record `draft-2026-12`, an Argon2id hash, 25 default categories, profile values saved, the refresh token rotated on restart, other sessions revoked on password change, the session revoked on logout.
  - **Server log:** no passwords, tokens or email addresses.
- **Test account** in the development database: `e2e-m1@example.test`. Its password is `TEST_PASSWORD` in `backend/tests/factories.py` (changed from `STRONG_PASSWORD` in `backend/tests/auth_support.py` during the run).
- **Found on the device and fixed on `feature/m2-tracking`:**
  - **Errors stayed visible:** after a failed submit, field errors stayed until the next submit. Forms now use `AutovalidateMode.onUserInteractionIfError`, and a widget test covers it.
  - **Misaligned error:** the terms checkbox error was indented differently from the other errors.
- **Not an app problem:** pressing Enter between fields only worked when the scripted keystrokes had short pauses; with pauses, Enter moved to the next field and submitted the form as designed.
- Screenshots were kept in the session's temporary folder, not in the repository.

## 2026-12-02 – M2 started: T-201 categories and T-202 income sources

- New branch `feature/m2-tracking` from `main`. Backlog: **T-409** (write the terms of use and privacy notice) added to M4, and the blockers table lists it as a gate for any sign-up outside the team.
- **T-201** (`/api/v1/categories`): list (by kind, archived on request), create, update (name, icon, colour, archive, order), delete.
  - **Sub-categories:** one level; the parent must be one of the user's live, unarchived, top-level categories of the same kind.
  - **Fixed after creation:** the kind and the parent.
  - **Delete:** soft. A category in use returns `409 category_in_use`. "In use" means it has sub-categories until transactions and budgets exist.
  - **Names:** unique per kind ignoring case (`409 duplicate_category`).
  - **Owner decisions (2026-12-04):** D-24, an in-use category is refused with 409 and the user is asked to archive it (PRD FR-05 aligned); D-25, one level of sub-categories.
- **T-202** (`/api/v1/income-sources`, migration `0005_income_sources`): only a name and kind are required.
  - **Amounts:** decimal strings with at most 2 decimals (JSON numbers rejected), returned with exactly 2.
  - **Other fields:** frequency and pay day are optional.
  - **Delete:** soft, freeing the name.
- **Shared:** field types for names, icons, colours and money in `app/schemas/common.py`; the model base maps `Decimal` to `NUMERIC(19,4)`.
- **Tests:** `tests/test_categories_api.py` and `tests/test_income_sources_api.py` (validation, duplicates, sub-category rules, archive and delete rules, money format, two-user isolation, database constraints, schema choices matching the constraints). The route-protection test covers the 8 new routes automatically.
- **Verification:** backend `pytest` 313 passed, `ruff`, `mypy --strict` (74 files) and `alembic check` clean; migration 0005 applied to the development database. Flutter: `flutter analyze` clean, `flutter test` 81 passed.

## 2026-12-04 – Category rules confirmed (D-24, D-25) and T-203 transactions table

- **Owner decisions** recorded in DECISIONS.md:
  - **D-24:** an in-use category is refused with `409 category_in_use` and the user is asked to archive it; nothing is archived automatically. PRD FR-05 was reworded to match.
  - **D-25:** one level of sub-categories.
- **Commits:** the form-error fix as `e2675ae`, and T-201/T-202 with their docs as `745c3a9`.
- **T-203** (`app/models/transaction.py`, migration `0006_transactions`, applied to the development database):
  - **Columns:** as in DATABASE.md §4.7. The amount is `NUMERIC(19,4)` and always positive; `type` is `income` or `expense` (`transfer` waits for F-42).
  - **Same-owner foreign keys:** `(user_id, category_id)` and `(user_id, income_source_id)`, so the database rejects another user's category or income source.
  - **CHECK constraints:** an expense needs a category; only income may have an income source; payment method and source are from fixed lists.
  - **Unique constraints:** `(user_id, idempotency_key)` and `(recurring_rule_id, recurring_occurrence_on)`. The recurring foreign key comes with `recurring_rules` in Phase 2.
  - **Indexes:** three partial indexes that skip deleted rows, the list index ordered newest first.
- **Category "in use"** now also covers live transactions: deleting such a category returns `409` with "Archive it instead to keep them in your history". In the database, the foreign key also stops a referenced category from being removed outright.
- **Tests:** `tests/test_transactions_table.py` covers exact amounts and defaults, every CHECK constraint, other users' categories and sources rejected by the database, idempotency keys per user, one recurring occurrence, the largest MVP amount, cascade on user deletion and the partial, newest-first indexes. Also an API test for deleting a category that has transactions.
- **Verification:** `pytest` 333 passed; `ruff`, `mypy --strict` (76 files) and `alembic check` clean.

## 2026-12-04 – T-204 transactions API

- T-203 committed as `8e85a18`. Owner postponed the Visual Studio Build Tools install; reminder recorded for the Windows check of the M2 Flutter screens.
- **Endpoints** (`app/api/v1/transactions.py`, `app/services/transaction_service.py`, `app/repositories/transaction_repository.py`): `POST /transactions`, `GET /transactions` (filters, cursor pagination, totals), `GET`, `PATCH` and `DELETE /transactions/{id}`.
- **Rules (service):**
  - **Categories and sources:** an expense needs an expense category; income may have an income category and a source. A deleted or archived category, or a deleted source, cannot be chosen, but transactions already in a since-archived category stay editable.
  - **Dates:** at most one year ahead.
  - **Server-set fields:** currency from the profile; source always `manual`.
  - **Updates:** checked as a whole transaction, so changing the type forces a matching category.
- **Idempotency:** the same key and body return the original (`201`); a different body, or a deleted original, returns `409 idempotency_key_reused`. A simultaneous retry that loses the race on the unique index is answered like a retry.
- **Listing:**
  - **Order:** newest date first, then creation order within a day, matching the documented index.
  - **Cursor:** an opaque base64 position; one extra row is fetched to know whether another page follows.
  - **Totals:** cover the whole filtered set.
  - **Filters:** a category filter includes its sub-categories; text search escapes `%` and `_`.
- **Tests:** `tests/test_transactions_api.py` (50): create, currency from the profile, every validation rule, type/category/source fit, archived and deleted references, other users' references, idempotency (retry, conflict, deleted, per user, malformed keys), get, order and totals, pages without gaps or repeats, every filter, invalid parameters, partial updates, type changes, editing in an archived category, delete (and the category becoming deletable), two-user isolation.
- **Verification:** `pytest` 388 passed; `ruff`, `mypy --strict` (81 files) and `alembic check` clean.

## 2026-12-04 – T-205 two-user isolation tests

- T-204 committed as `33ee4d0`.
- `tests/test_isolation.py` (19 tests). Ravi, signed in as himself, uses Asha's IDs:
  - **In every path:** 404, with a body identical to a random ID's.
  - **In every request body:** the same 422 field error as an unknown ID, and nothing created.
  - **In every query filter:** the same empty page and zero totals.
- **Snapshots:** everything Asha can read (account, profile, categories, income sources, transactions) is identical before and after each attempt. Ravi changing his own account, profile, onboarding and sessions leaves Asha untouched.
- **Self-checking:** the covered routes and fields are compared with the ones the app exposes (`iter_route_contexts`, path parameters, `*_id` body fields and query parameters). A new endpoint or field that takes an ID fails the suite until it gets a case.
- **Proof the tests bite:** removing the user condition from `category_repository.get` made 5 cases fail, and from `transaction_repository.get` 3 cases; both files were restored.
- **Verification:** `pytest` 407 passed; `ruff`, `mypy --strict` (82 files) and `alembic check` clean.

## 2026-12-04 – T-012 Money type and the M2 Flutter screens (T-206 – T-208)

- T-205 committed as `4ceadea`.
- **New dependency:** `decimal` 3.2.7 (owner-approved; brings `rational` 2.2.3).
- **T-012** (`core/money/money.dart`): `Money` (a `Decimal` plus a currency) with exact arithmetic, API strings with 2 decimals, and no mixing of currencies.
  - **Formatting:** en-IN digit grouping (₹1,00,000.00); en-US and en-GB group by thousands. It is written by hand because `intl` formats through `double`.
  - **Input:** `MoneyInput` checks typed amounts with the API's limits (positive, at most 2 decimals, at most 999,999,999,999.99; grouping commas ignored).
- **Home** (`app/home_shell.dart`): Transactions, Categories and Income, with a bottom navigation bar on phones and a navigation rail on wide windows. The placeholder dashboard was removed. The account menu is in every section's app bar.
- **T-206** (`features/transactions/`): days as headings, newest first; en-IN amounts (expenses `−₹450.00`, income `+₹1,25,000.00`); income and expense totals for the filters.
  - **Filters:** search (debounced), type, date range and category.
  - **Loading:** more transactions load automatically at the end of the list; pull to refresh.
- **T-207:** add/edit form with type, amount, date, category (sub-categories as "Food › Snacks"; a category is required for expenses), income source (income only), merchant, payment method and note.
  - **Adding:** the + button on phones, a toolbar button and Ctrl+N on wide windows.
  - **Retries:** one idempotency key per form, so retrying a failed save cannot create a duplicate.
  - **Edits:** only changed fields are sent.
  - **Delete:** immediate; Undo recreates the transaction (the API has no undelete).
- **T-208:** categories by kind, sub-categories indented under their parent, archived ones on request; add (with parent, colour and icon), edit, archive and restore. Deleting a category in use shows the server's message with an Archive action (D-24). Income sources: list with the formatted expected amount, add or edit (kind, amount, frequency, pay day), mark active or inactive, delete. Drag-to-reorder is not done yet.
- **Per-user data:** categories, income sources, the profile and the transaction list reload when a different user signs in (`signedInUserIdProvider`), so one user's data is never shown to the next.
- **Tests:** 44 new (Money and dates; list, filters, paging, +/Ctrl+N, navigation; form add, validation, idempotent retry, income, type switch, server errors, partial edit, delete with undo; category and income-source management; accessibility in both themes). Existing tests now expect the transaction list as home.
- **Verification:** `flutter analyze` clean, `dart format` clean, `flutter test` 125 passed. Not yet checked visually on a device.

## 2026-12-04 – M2 checked on Android and Windows

- **Android emulator** (debug APK, local backend, the `e2e-m1@example.test` account): the saved session survived the app update.
  - **Navigation:** the transaction list opens with the bottom navigation and the + button.
  - **Adding:** an expense (₹1,250.50, Groceries, Fresh Mart) shows under "Today" as `−₹1,250.50` with its icon and colour, and the totals update.
  - **Other sections:** the 18 default categories show with their icons and colours; the income empty state shows.
- **Windows desktop** (first Windows build, 52 s, after the owner installed Visual Studio Build Tools and turned on Developer Mode):
  - **Window and file:** the window is titled SpendScope; `spendscope_app.exe` reports product, description and company "SpendScope" after the `Runner.rc` fix (it had Flutter's `com.example` template values).
  - **Login:** wide layouts work, and login works with the keyboard alone (Tab, Enter).
  - **Navigation:** the side navigation rail and the "+ Add" toolbar button show, with no floating button.
  - **Ctrl+N:** opens the add form, also before anything is clicked.
  - **Adding and categories:** an income shows as `+₹45,000.00`, and the Categories tab works in the rail.
- **Server log:** every request succeeded, with no tokens or email addresses.
- Screenshots were kept in the session's temporary folder.

## 2026-12-04 – M2 merged; T-301 monthly budgets (backend)

- **M2:** T-012 and the M2 screens committed as `e1cb080`, then `main` fast-forwarded to it. `feature/m2-tracking` was kept. New branch `feature/m3-budgets`.
- **T-301** (`app/models/budget.py`, migration `0007_budgets`, `app/services/budget_service.py`, `app/api/v1/budgets.py`): calendar-month budgets (D-18), one row per category or overall per month (D-19).
  - **Uniqueness:** two partial unique indexes; `409 duplicate_budget`.
  - **Categories:** a category budget is for a top-level expense category, and its spent includes the sub-categories (D-25).
  - **Status:** spent, remaining and percent are computed on read; `ok`, `warning` (from the first alert threshold) or `exceeded` (over the limit).
  - **Repeating budgets:** copied into a month the first time it is read (`ON CONFLICT DO NOTHING`). A deleted or non-repeating latest row ends the series, and a deleted month is not filled in again.
  - **Edits:** apply to that month only.
  - **Categories in use:** a category with a live budget cannot be deleted (D-24).
- SQLAlchemy 2.1 deprecates `.distinct(column)` for DISTINCT ON; `postgresql.distinct_on` is used instead (the deprecation showed as test warnings).
- **Tests:** `tests/test_budgets_api.py` covers the API example's numbers (spent ₹4,870.50 including a sub-category, 81.18%, warning), exceeded with negative remaining, custom thresholds, duplicates, recreating after delete, validation, the default month in the user's time zone, carry-forward (copy, edits per month, non-repeating, deleted month), get, update and delete, category in use, and cascade.
- **Concurrency test:** two database connections in two threads both pass the duplicate check before inserting; exactly one budget is created and the other request gets `409`.
- **Isolation:** the T-205 self-check required the new routes and field, and they were added.
- **Verification:** `pytest` 451 passed with no warnings; `ruff`, `mypy --strict` (88 files) and `alembic check` clean; migration 0007 applied to the development database.

## 2026-12-04 – T-302 savings goals and T-303 analytics (backend)

- T-301 committed as `ece1a24`. The owner pre-approved `fl_chart` for T-305.
- **T-302** (`app/models/savings_goal.py`, migration `0008_savings_goals`, `goal_service.py`, `app/api/v1/goals.py`): goals with progress (saved, remaining, percent).
  - **Contributions:** may be negative (a withdrawal), never zero, and cannot be dated in the future.
  - **Removing a contribution:** soft delete (`DELETE …/contributions/{id}`, listed in the API spec, added after the first pass).
  - **No overdrawing:** neither a withdrawal nor removing a deposit can take savings below zero; the goal row is locked during a contribution, so simultaneous withdrawals are checked one after the other.
  - **Status:** automatic achieved/active; the user can pause, cancel or reactivate; a cancelled goal takes no contributions. Saving is not spending (D-17).
- **T-303** (`analytics_service.py`, `app/api/v1/analytics.py`):
  - **Dashboard:** totals, savings rate, spending by main category (sub-categories rolled up), budget status counts, active and achieved goals, 5 recent transactions.
  - **Spending by category:** any inclusive date range.
  - **Trend:** 1–24 months, zero-filled.
- **Tests:** `tests/test_goals_api.py` and `tests/test_analytics_api.py` (the API example's figures in miniature, roll-up, empty months, defaults, invalid parameters, a second user sees nothing). The isolation self-check required the 6 goal routes; its path filling now handles routes with two IDs.
- **Verification:** `pytest` 507 passed with no warnings; `ruff`, `mypy --strict` (99 files) and `alembic check` clean; migration 0008 applied to the development database.

## 2026-12-04 – T-305 dashboard, T-306 budgets and goals screens (Flutter)

- Added `fl_chart` 1.3.2 (pre-approved by the owner; it brings `equatable`). Only its candlestick chart, which SpendScope does not use, imports the deprecated `flutter/material.dart`.
- **Navigation:** Home (dashboard), Transactions, Budgets, Goals, More (categories, income sources). The app now lands on the dashboard after sign-in (PRD §6 step 8); `/home/goals/{id}` is a full-screen goal page.
- **T-305** (`lib/features/dashboard`): month switcher; income, expenses, net and savings rate; a donut chart and list of spending by main category; a six-month income/expense bar chart; budget status counts; goal progress; recent transactions; an "Add your first expense" empty state. Charts have text descriptions for screen readers, and every amount shown as text comes from `Money`.
- **T-306** (`lib/features/budgets`, `lib/features/goals`):
  - **Budgets:** per month, the overall budget and one per main expense category, with "On track / Near the limit / Over budget" in words as well as colour; add, edit, delete.
  - **Goals:** goals with progress; add or edit a goal; a goal page to add money, withdraw, remove an entry, pause, cancel, reactivate or delete.
- **Snackbar fix:** on phones the "Expense added" SnackBar was shown by the navigation shell's outer `Scaffold`, so it covered the transactions screen's + button for a moment. The phone shell is now a `Column` with the navigation bar, so the section's own `Scaffold` shows the SnackBar and moves its + button up. A test checks the button sits above the SnackBar.
- Dashboard, budget and goal data are reloaded each time their screen opens (`autoDispose` providers), so new transactions show up without manual refresh.
- **Verification:** `flutter analyze` clean; `flutter test` 144 passed (new: months, dashboard, budgets, goals; existing tests updated for the new navigation).
- **Device check** (debug builds against the local backend; demo budgets, goals and six months of transactions for the E2E account):
  - **Android** (`Medium_Phone_API_37.0`, portrait): dashboard totals, donut and trend charts, budgets, goals, adding money, five-tab navigation. After "Expense added" the + button sits above the SnackBar. The dashboard showed a new expense without a manual refresh. In landscape the phone switches to the navigation rail.
  - **Windows:** navigation rail, "Add budget" and "Add goal" buttons in the app bar instead of +, dashboard, budgets, goals, More.
  - **Fixed after the check:**
    - The dashboard showed a reached goal as "In progress": it passed a fixed `active` status instead of the API's `status`.
    - The goal page centred its content vertically (it reused `FormPage`); it is now a top-aligned page.
    - Each fix has a widget test.
  - **Tooling:** the Windows app is now driven without touching the rest of the desktop. Screenshots come from the app window (`PrintWindow`), and clicks and typing are posted to its `FLUTTERVIEW` window.

## 2026-12-04 – M3 merged; T-304, T-401, T-402 (backend); receipt and AI scopes

- **M3:** the device-check fixes were committed as `814eb98`, and `feature/m3-budgets` was merged into `main` as `5236c7a`.
- **Before a GitHub push:**
  - `.env` is ignored and was never committed; only `.env.example` is tracked.
  - A scan of every commit found no real secret from `.env` and no token or private-key patterns. It prints key names only.
  - The local `.env` still uses the placeholder `JWT_SECRET`, which is fine for development only.
  - The `gh` CLI is not installed, so the owner creates the private repository and pushes.
- **T-304** (`GET /reports/monthly/{month}`, `app/api/v1/reports.py`):
  - The month's totals, savings rate, transaction count and daily average.
  - The previous month's totals and the change in spending; categories with their previous amount.
  - The month's budgets, net goal contributions and the 3 largest expenses.
- **T-401** (`GET /transactions/export.csv`, `export_service.py`):
  - The inclusive range defaults to this month. The file is UTF-8 with a byte order mark for Excel.
  - Text starting with `=`, `+`, `-`, `@`, a tab or a carriage return gets a leading `'`.
- **T-402**:
  - **Export:** `POST /users/me/export` returns one JSON file with every table that has a `user_id`. A test fails if a new table is missing. Hashes are never included.
  - **Deletion:** `DELETE /users/me` needs the password and revokes every session at once; access tokens stop working because the account can no longer sign in.
  - **Cancellation:** signing in during the 30-day grace period cancels the deletion. That changes an M1 rule; `test_auth_login.py` now checks that an account past the grace period cannot sign in.
  - **Purge:** `python -m app.jobs.purge_deleted_accounts` hard-deletes accounts after the grace period, and `ON DELETE CASCADE` removes their data. It still needs scheduling (T-404).
  - **Rate limit:** wrong passwords for deletion are limited per account.
- The isolation self-check now treats only `id` and `*_id` path parameters as IDs, so `{month}` is not one.
- **Scoped for Phase 2** (docs only, before the privacy notice T-409; API_DOCUMENTATION.md §3.15):
  - **Receipts and UPI screenshots:** UPI payment screenshots alongside receipts; Android gallery and share; Windows paste and drag and drop. Results go into the quick-add form; `receipt_id` is read from `receipts.transaction_id`. A separate cloud OCR consent; UPI IDs and phone numbers are masked.
  - **AI chatbot:** logging expenses as drafts the user confirms (F-47, `source = 'assistant'`).
  - **New tasks:** T-519 – T-523.
- **Verification:** `pytest` 533 passed; `ruff`, `mypy --strict` (107 files) and `alembic check` clean.

## 2026-12-05 – T-401 and T-402 in the app

- The owner chose: two commits for the M4 backend and the scope docs; signing in within 30 days cancels a deletion; `file_picker` for saving files.
- **Package:** added `file_picker` 13.4.1, a federated package (`android_file_picker`, `windows_file_picker`) with no `flutter/material.dart` imports. Its `saveFile` shows the system save dialog on Android and Windows. It sits behind `FileSaver` (`lib/core/files/file_saver.dart`) so tests use a fake.
- **More → Your data:**
  - **Export transactions (CSV):** a date range picker that defaults to this month.
  - **Download all my data:** the JSON export. Both use the file name the backend sends (the name only, never a path).
  - **Delete account:** a page with what happens and when, an "I understand" box, then the password. On success the app forgets the session (`SessionController.forgetSession`, no backend call, because every session has already ended) and shows the purge date with how to cancel.
- **Test support:** `FakeBackend` sends `String` bodies as they are (CSV); `pumpSpendScopeApp` takes extra provider overrides.
- **Verification:** `flutter analyze` clean; `flutter test` 152 passed (new: file name parsing, data download, cancelled save, CSV range and byte order mark, deletion with a wrong and a right password, accessibility in both themes).

## 2026-12-05 – Device check of exports and deletion; T-409 drafts

- **Android emulator** (debug build against the local backend; the emulator kept returning to landscape, so the app showed the navigation rail):
  - **Data download:** "Download all my data" opened Android's own save dialog with `spendscope-export-2026-12-05.json` in Downloads. The saved file had 28 transactions, 4 budgets and 2 goals, and no password hash.
  - **CSV:** "Export transactions (CSV)" defaulted to 1–5 Dec. It saved `spendscope-transactions-2026-12-01_2026-12-05.csv`, starting with the byte order mark (`ef bb bf`), with a header and 8 rows of 10 fields and CRLF line endings.
  - **Deletion:** delete account with the password led to the welcome screen with "Your account will be deleted on 4 Jan 2027. Sign in before then to cancel." In the database the deletion was pending and no session was live.
  - **Cancellation:** signing in again cancelled it; the database shows nothing pending, the backend logged "Account deletion cancelled by signing in", and all data was intact.
- **Windows** (debug build):
  - The app opened signed out, because the deletion had revoked its session.
  - After signing in, both exports opened the Windows "Save File" dialog with the suggested name and wrote the files: JSON with the same counts; CSV with the byte order mark and 8 rows.
  - The dialog ignored a file name set programmatically and saved to its default folder, the app's working directory under `build/` (ignored by git). The files were moved to the scratchpad.
  - Deleting on Windows was not repeated: the app window had been minimized on the owner's desktop, and the flow is the same Dart code verified on Android. Clicks sent to the minimized window reached nothing; the backend log shows no request from them.
- **T-409 drafts** in `docs/legal/`:
  - **Privacy Notice:** DPDP Act 2023 structure; an itemised table of what is collected and why; optional receipt/UPI scanning and AI assistant with separate consent; sharing, storage region, retention, the 30-day deletion recovery, rights, grievances, security, 18+ only, and changes.
  - **Terms of Use:** written in plain English.
  - **Review checklist:** placeholders to fill in, points for a lawyer (DPDP Rules 2025 timelines, log retention, languages, the liability wording), and product gaps.
  - **Product gaps found:** there is no age confirmation at sign-up, and soft-deleted items are kept until the account is deleted.

## 2026-12-05 – 18+ confirmation, purge of deleted items, T-407 screens

- **Owner's details in the documents:**
  - Mugesh M, individual developer, Chennai, Tamil Nadu, India; Grievance Officer Mugesh M; contact `privacy@spendscope.app`, as the owner asked.
  - Jurisdiction: Chennai, Tamil Nadu.
  - No bracketed placeholders remain, and a test checks this.
  - Not-yet-decided items are stated honestly: not yet hosted, no outside service providers yet, no backups yet (with the 35-day overwrite promised once there are). The review checklist says to confirm control of the `spendscope.app` domain before publishing.
- **18+ (DPDP Act §9):**
  - Registration requires `confirmed_adult: true` and the current terms version `2026-12` (`app/core/legal.py`).
  - Migration `0009` adds `users.adult_confirmed_at`.
  - User objects carry `accepted_current_terms`; `POST /users/me/terms` records acceptance of the new version.
- **Erasing deleted items (Privacy Notice §6):**
  - `retention_service.purge_deleted_items` erases soft-deleted transactions, budgets, goals (with their contributions), contributions, categories and income sources 30 days after deletion.
  - The foreign keys do not cascade, so it goes in order, and categories and income sources still referred to wait.
  - One daily job, `python -m app.jobs.purge`, now runs it and the account purge (replacing `purge_deleted_accounts`).
- **T-407 in the app:**
  - **Documents:** `assets/legal/` holds copies of `docs/legal/`, and a test fails if they differ. They are shown by a small built-in Markdown viewer (`core/widgets/markdown_text.dart`; no new package). It handles headings, lists, tables as cards on phones, bold text and links between the two documents.
  - **Routes:** `/legal/terms` and `/legal/privacy` open in any state. They are linked from sign-up, the updated-terms screen and More → About.
  - **Sign-up:** separate "I am 18 or older" and "I accept the Terms of Use and Privacy Notice" boxes.
  - **Existing accounts:** an account on an older version is held on "Please review our updated terms" until it ticks both boxes and accepts. From there it can read both documents, download its data, delete the account or log out (Terms §10).
- **Found while testing:**
  - The new checkboxes validated against a stale value, so their error did not clear when ticked; they now check the field's own value.
  - Loading the documents through the asset bundle's cache made a test hang depending on test order; the two small files are now read without the cache.
- **Verification:** `pytest` 546 passed; `ruff`, `mypy --strict` (112 files) and `alembic check` clean; migration 0009 applied to the development database. `flutter analyze` clean; `flutter test` 165 passed (new: document copies and placeholders, the updated-terms gate, reading documents before signing up, the 18+ box, accessibility).

## 2026-12-05 – Device check of T-407; T-405 Android release setup; icons; MSIX configuration

- **Leftovers from the previous session:** the backend shell had already ended (port 8000 free). An idle Gradle daemon was reused for the builds, then stopped.
- **T-407 device check:**
  - **Android:**
    - The test account, on the old draft consent, was held on "Please review our updated terms".
    - The Terms of Use and the Privacy Notice opened in the viewer, and the link between them worked.
    - Accepting stored version 2026-12 and the age confirmation, then showed the dashboard.
    - At sign-up, submitting without "I am 18 or older" showed the error. A new account (`e2e-t407@example.test`) with both boxes went straight to onboarding, with both recorded.
  - **Windows:** with the test account's consent reset to the draft, the gate appeared; the Privacy Notice read cleanly; accepting showed the dashboard.
  - **Fixed after the check:** the gate's two "Read…" buttons touched when they wrapped (now `runSpacing`); table labels ending in "?" got an extra colon.
- **T-405 Android release:**
  - **Application ID:** `in.spendscope.app` (namespace too; the Kotlin package is written with `` `in` ``).
  - **Signing:** release signing comes from the git-ignored `android/key.properties` (template `key.properties.example`), falling back to the debug key with a warning. The owner creates the upload key (frontend README).
  - **Cleartext:** `android:usesCleartextTraffic="false"`.
- **Found on the emulator:** a release APK built with `API_BASE_URL=http://10.0.2.2:8000` still reached the HTTP backend; the log shows a 401 from a deliberately wrong password. Flutter's networking ignores Android's cleartext setting.
  - **Fix:** `SecureConnectionInterceptor` in `core/network/api_client.dart` allows only HTTPS in release builds, and plain HTTP to `10.0.2.2`, `localhost` and `127.0.0.1` in debug builds. It applies to Windows too.
  - **Re-checked:** the rebuilt release APK shows "SpendScope only connects to its server over a secure connection (HTTPS)", and the backend received no request.
  - **Tests:** `test/core/network/secure_connection_test.dart`.
- **Icons:** `tool/generate_icons_test.dart` draws them with the in-app logo painter (now public `SpendScopeMarkPainter`):
  - **Android:** legacy mipmaps, plus an adaptive icon with the gradient background as an XML drawable, the mark as foreground and a monochrome layer for themed icons.
  - **Windows:** `app_icon.ico` with PNG images at 16–256 px.
  - **MSIX:** a 512 px logo.
  - **Checked:** the new icon on the emulator's home screen, and in the icon extracted from the Windows `.exe`. The `.exe` copyright now reads "Copyright (C) 2026 Mugesh M".
- **T-406 MSIX:** `msix_config` in `pubspec.yaml` (display name, publisher Mugesh M, identity `in.spendscope.app`, the logo, `internetClient` only, `en-in`). The `msix` tool and a signing certificate wait for the owner's approval.
- **Verification:** `flutter analyze` clean; `flutter test` 169 passed. Release APK and Windows release build both build.

## 2026-12-05 – MSIX build, T-403 security review, T-408 accessibility pass

- **Commits:** `2ff06a4` (HTTPS-only release, device-check fixes) and `07a6e5a` (Android release setup, icons, MSIX settings, docs). `android/key.properties` stays ignored.
- **Signed Android bundle:** not built yet. The owner's `android/key.properties` still holds the template placeholders for `storeFile`, `storePassword` and `keyPassword`, and no keystore exists at the template path. This was checked by key name only; the values were never printed. The build runs once the file is filled in.
- **MSIX:**
  - Added `msix` 3.18.0 (dev). Its built-in test certificate has a public private key, so it is not used.
  - `windows/packaging/New-TestCertificate.ps1` lets the owner create their own self-signed certificate (subject `CN=SpendScope Test, O=Mugesh M, C=IN`, as `publisher` in `msix_config`).
  - `dart run msix:create --sign-msix false` built an unsigned package whose manifest has identity `in.spendscope.app`, that publisher, `internetClient` plus `runFullTrust`, and `en-in`.
  - Release builds may now use plain HTTP to `localhost` and `127.0.0.1` only (traffic that never leaves the computer), so a locally installed package can reach the local backend. `10.0.2.2` and everything else stay HTTPS-only.
- **T-403 (SECURITY.md §11):** new `tests/test_security_checklist.py`, covering every money field, the logs of a full flow and the per-account limit. Two fixes:
  - **Exponent money strings:** `"1e3"` was accepted on all 11 money fields; money strings must now be plain digits.
  - **Per-account limit:** the general limit of 120 signed-in requests a minute was documented but missing; it is now in `get_auth_context`.
  - **Already covered** by existing self-checking tests: requests without sign-in, two-user isolation and secrets.
- **T-408:** new `test/accessibility/large_text_small_screen_test.dart` opens 18 screens (dashboard, transactions and form, budgets and dialog, goals, goal page and money dialog, More, categories, income sources, Privacy Notice, delete account, updated terms, onboarding, welcome, login, registration). Each runs at 2x text on a 320 x 568 phone with long names and large amounts, and must meet the tap-target, label and contrast guidelines. Fixes:
  - **Amount rows:** a ListTile with a trailing amount failed to lay out; with thousands of cascading errors the first run seemed to hang. The new `AmountTile` puts the amount below the title when it does not fit beside it, and a screen reader reads the row as one item. It is used on the dashboard and the transaction list.
  - **Month switcher:** the month name now wraps.
  - **Dialogs:** budget, goal, money, category and income source dialogs scroll.
  - **Dialog contrast:** Material's default dialog background left green button text at 4.49:1; dialogs now use the card surface.
- **Verification:**
  - Backend: `pytest` 661 passed; `ruff` and `mypy --strict` (113 files) clean.
  - App: `flutter analyze` clean; `flutter test` 187 passed.

## 2026-12-06 – T-404 hosting (D-12 approved), signed bundle still blocked

- **Signed Android bundle:** `android/key.properties`, last saved at 21:30, still has empty `storePassword` and `keyPassword`, checked by length only. Gradle's error: "Failed to read key upload … password was incorrect". The bundle, and the merge of `feature/m4-release` into `main` that waits on it, are on hold. `feature/t404-hosting` was branched from the tip of `feature/m4-release`, so it already contains all of M4.
- **Cleanup:** the previous session's backend shell had ended. One idle Gradle daemon (from the build) was stopped.
- **D-12:** Azure for Students, Central India, for the first deployment; DigitalOcean BLR1 as the paid path (docs/DECISIONS.md §1, docs/DEPLOYMENT.md). Azure Flexible Server offers **PostgreSQL 18** (GA since November 2025), the same as development, so no version change is needed.
- **T-404 code:**
  - **Container image:** `backend/Dockerfile` (python:3.12-slim, non-root user, one Uvicorn worker, no secrets) and `.dockerignore`. Docker is not installed here, so the first build happens in Azure (`az acr build`).
  - **Proxy-aware rate limits:** `TRUSTED_PROXY_HOPS` (default 0). Behind Container Apps ingress (1 hop), the rate limits use the address the ingress appended to `X-Forwarded-For`, never one the client sent. Otherwise every request would look like the proxy, and the 3-per-minute registration limit would apply to all users together.
  - **Database TLS:** in production the settings refuse a `DATABASE_URL` without `sslmode=require` or `verify-full`.
  - **Tests:** `tests/test_client_ip.py`.
- **T-404 docs:** docs/DEPLOYMENT.md covers the services, secrets, first deployment with `az` commands, each new version, the checks before external users and the DigitalOcean path:
  - migrations as a manual job, run before each new API version;
  - the nightly purge as a scheduled job at 02:00 IST;
  - 35-day database backups;
  - Log Analytics retention of 90 days.
- **Privacy Notice §4–§6:** now names Microsoft Azure, storage in the Central India region (Pune) and 35-day backups (the app's copy is updated too). Publish only once the deployment matches.
- **Verification:** `pytest` 669 passed; `ruff` and `mypy --strict` (114 files) clean; the Flutter document tests pass.

## 2026-12-08 – Signed bundle verified, M4 merged, T-404 scaffolding completed

- **Signed Android bundle:** the owner saved both passwords in `android/key.properties` (checked by length only, never printed). `flutter build appbundle --release` built `app-release.aab` (52.4 MB) in 155 s. `jarsigner -verify` reports "jar verified". The bundle has one signer, its certificate matches the upload key in the keystore (SHA-256 compared), and it is not the debug key. The certificate is valid until 2054. The warnings (self-signed, no timestamp, JarInputStream) are normal for Android upload keys and bundles. This bundle has no `API_BASE_URL` and was built from the T-404 working tree, so it was a signing check only and is not for upload.
- **M4 merged:** `feature/m4-release` merged into `main` with `--no-ff` (`1940481`) in a temporary worktree, so the uncommitted T-404 files stayed untouched. The merged tree is identical to `43349aa`. The new commits were scanned for key files and passwords, and `main` was pushed to `origin` (`5236c7a..1940481`). `feature/m4-release` itself was not pushed (still 8 commits ahead of `origin`).
- **T-404, gaps filled:**
  - **Purge job logs:** `app/jobs/purge.py` now sets up the API's JSON logging. Before, Python dropped its INFO records, so the "Account purged" audit records never reached the log store. New `tests/test_purge_job.py` fails without the fix.
  - **Purge job command:** argparse, which the Azure CLI uses, rejects `--args "-m" "app.jobs.purge"` (tested). So the hosted job now runs `python app/jobs/purge.py`, and the Dockerfile sets `PYTHONPATH=/srv/spendscope` so that works. Checked in a copy of the image layout: imports fail without it and succeed with it.
  - **Deploy-time migrations:** `scripts/Deploy-Api.ps1` refuses uncommitted backend changes and tags the image with the commit. It builds in ACR, runs `spendscope-migrate` and waits for Succeeded, then updates the purge job and only then the API. If the migrations fail, the API keeps its previous version. Dry-run with a fake `az` covered success, a failed migration and a dirty tree.
  - **docs/DEPLOYMENT.md:**
    - Secrets are generated into PowerShell variables (never shown, typed or saved), and the API and jobs pull images with managed identities instead of a registry password.
    - Command fixes from the CLI reference: `firewall-rule create` takes `--server-name`; jobs use `--mi-system-assigned`, the app `--system-assigned`.
    - New §5 Backups and restore: 35-day point-in-time restore, a restore test that deletes the copy afterwards, and an optional `pg_dump` export through a temporary firewall rule, deleted within 35 days.
    - New §6 Logs: what is and is not logged, and a Log Analytics query.
    - New checklist item: a database login for the API that is not the server admin.
  - **docs/DECISIONS.md:** the D-12 row had a blank line before it, so it was cut off from its table; fixed.
- **Image layout check (no Docker here):** the files the Dockerfile copies, with production settings and no `.env`:
  - `app.main` and the purge job import, and the API docs are off.
  - `alembic upgrade head --sql` runs all migrations up to `0009`.
  - A `DATABASE_URL` without TLS is refused.
- **Verification:** `pytest` 670 passed; `ruff` (check and format) and `mypy --strict` (115 files) clean. `Deploy-Api.ps1` and all PowerShell blocks in DEPLOYMENT.md parse in Windows PowerShell 5.1. Nothing was run against Azure: `az` and Docker are not installed, and creating resources is the owner's step.

## 2026-12-08 – M5A started: receipt upload and private storage (T-508)

- **Merges:** T-404 committed as `bcd715a` (backend) and `ccf3580` (docs), pushed with `feature/m4-release`, merged into `main` (`ed3b0fa`) and pushed. `feature/m5-ocr-ai` was created from it. A first `git merge -F -` failed (`git merge` cannot read the message from standard input), so the branch briefly started from the old `main`; it was reset to `ed3b0fa` before any work.
- **Owner's decisions:**
  - D-09: **Tesseract on our own server**, images only (JPEG, PNG) at first.
  - Receipts (M5A) and the AI assistant (M5B) move up to M5; automation and email (with the public release gate T-505) become M6.
  - The Azure deployment waits until M5 is built and its migrations are tested locally.
- **New dependencies:** `pillow` 13.0.0 (check images and re-encode them without metadata) and `python-multipart` 0.0.34 (FastAPI file uploads). Neither has dependencies of its own.
- **T-508:**
  - **Table:** migration `0010` creates `receipts` (DATABASE.md §4.12). Same-owner foreign key to `transactions`; `UNIQUE (transaction_id)`; `UNIQUE (user_id, sha256)`, so the same file uploaded twice is one receipt and retries are safe.
  - **API:** `POST /receipts` (`202`, or `200` with `duplicate: true`), `GET /receipts`, `GET /receipts/{id}`, `GET /receipts/{id}/image` (`no-store`, `nosniff`), `DELETE /receipts/{id}`.
  - **Images (`app/utils/images.py`):** the type comes from the magic bytes and must match the decoded format. Over 40 megapixels is refused before decoding. The stored copy is turned upright and re-encoded without EXIF (GPS), comments, colour profile or appended bytes, with the longer side capped at 3000 px.
  - **Storage (`app/integrations/storage.py`):** `FileStore` interface and a local store with atomic writes and checked keys, under `receipts/<user id>/<receipt id>.<ext>` in `FILE_STORE_DIR` (default `backend/var/files`, git-ignored).
  - **Deletion:** images go with the receipt (at once), with a deleted transaction when it is erased after 30 days, and with the account at its purge. Files are removed only after the database commit; a failure is logged, not raised.
  - **Export:** the data export includes receipts, without the storage path.
  - **Body size limits (SECURITY.md §8, promised but missing until now):** `app/core/body_limit.py`. It allows 1 MiB per request and 10 MiB + 64 KiB for uploads, checks the declared length, and counts bodies sent without one.
    - **Found while testing:** FastAPI turns any error raised while it reads a body into a generic 400. The counter therefore raises an `HTTPException(413)`, which FastAPI passes through.
- **Database:** migration `0010` applied to the local development database (`alembic current`: `0010 (head)`); the test suite also checks that it can be reversed and reapplied.
- **Verification:** `pytest` 723 passed (53 new: images, storage, body limits, the receipts API, purges, the export, isolation for the three receipt routes); `ruff` and `mypy --strict` (129 files) clean.
- **Next (T-509, T-519):** the `OcrProvider` interface with Tesseract, the receipt and UPI parsers, processing after upload, and `POST /receipts/{id}/confirm`. Tesseract is not installed on this computer yet.

## 2026-12-08 – M5A: reading receipts and UPI screenshots with Tesseract (T-509, T-519, T-521 server)

- **Commits before this work:** T-508 as `b184911` (backend) and `a3ea6e0` (docs, with the finished backlog update that an API connection error had interrupted; nothing had been half-written).
- **Tesseract:** the owner installed v5.4.0 (English) at `C:\Program Files\Tesseract-OCR`. `TESSERACT_CMD` was added to the **repository-root** `.env` (git-ignored), because `backend/.env` is not read by the settings. Forward slashes are used: inside double quotes the `.env` loader turns `\t` (in `\tesseract.exe`) into a tab. `.env.example` documents `OCR_PROVIDER`, `TESSERACT_CMD` and `TESSERACT_LANGUAGES`.
- **Reading (T-509):**
  - **OCR adapter:** `app/integrations/ocr.py` has the `OcrProvider` interface and the Tesseract adapter. It works on a grayscale, contrast-stretched PNG of the cleaned image, enlarged to at least 1200 px. It runs with `--psm 4` and TSV output (lines and mean word confidence), without a shell, with a 60 s limit. `OCR_PROVIDER=none` switches scanning off.
  - **Background reading:** after `202`, a FastAPI background task reads the image (`pending` → `processing` → `processed`/`failed`). A dependency, `get_task_session_factory`, gives it its own database session, which tests replace with their rolled-back one. An unexpected error marks the receipt `failed` instead of leaving it `processing`.
  - **Confirming:** `POST /receipts/{id}/reprocess` reads the image again. `POST /receipts/{id}/confirm` creates the transaction with `source = "receipt"` through the new `transaction_service.add_transaction` (same validation, no commit) and links the receipt in one commit, with the receipt row locked. A late background read never undoes a confirmation.
- **Parsing (`app/services/receipt_parsing.py`):**
  - **Receipts:** merchant, day-first dates, total (Grand Total / Net Amount before a plain Total; never a sub total or quantity), and tax (Total Tax, or CGST + SGST; none when CGST and SGST differ, because one was misread). Amounts never come from dates, times, percentages, GSTINs or units such as `450ml`.
  - **UPI screenshots (T-519):** app (GPay, PhonePe, Paytm, BHIM), payee, amount, date and time, UTR and status. Failed or pending payments get a warning. A second screenshot with the same UTR gets `duplicate_upi_reference`.
  - **Masking:** UPI IDs, emails and Indian mobile numbers are masked before `ocr_raw_text` is stored.
  - **`receipt_id` (T-521 server part):** transaction responses now include it, read from `receipts.transaction_id`.
- **Real Tesseract results (rendered images, Arial):**
  - Clean receipt and GPay screen: every field right (confidence 0.95 and 0.92, about 0.3 s each).
  - Tesseract drops the ₹ sign (`₹450` → `450`); the "line that is only an amount" rule covers it.
  - A tilted, blurred, faded JPEG showed three OCR slips, which are now handled: `29/1 1/2026` (split digits are joined), `CGST 42.86` for `12.86` (the tax is left out), and `Total Oty` for `Total Qty`.
  - `tests/test_ocr_tesseract.py` runs these through the real program and skips when Tesseract or a font is missing.
  - **Real GPay screenshots:** the owner ran `python -m tools.scan_receipt var\samples` (from `backend/`) on 3 of their own screenshots and reported three problems:
    - **Cropped "Paid to" screen read as a receipt:** it has no UPI marker or UTR, so the merchant came out as "Paid to" and the currency as `null`. GPay's "Paid to" followed by "Banking name:" now counts as UPI, and the banking name (else the "Paid to" name, stripped of noise like a trailing `$` or a leading `@`) is the payee.
    - **₹ read as `¥`:** next to UPI wording (Paid to, Banking name, UPI), a `¥` before an amount is now a rupee sign, so the currency is INR.
    - **Partly hidden phone numbers stored:** GPay's `+91 •••••1234` was read as `+91 cocee *1234` and slipped past the phone mask. Such numbers are now masked as `+91 ****[PHONE]`, after full numbers.
    - **After the fixes:** all 3 are `upi_screenshot` with the right payee, amount, date and time. The two full screens also have the right UTR and `gpay`. No phone fragment is left in the masked text.
    - **Tests:** they use invented names. The real images stay in the git-ignored `backend/var/samples/`.
    - **Still stored, not masked:** the masked text still holds the owner's own name ("From: …") and the last four digits of their bank account, as GPay shows them. Masking account digits could be a later step.
    - **Still to test:** a real paper receipt.
- **Live check on the real server** (Uvicorn on port 8765, development database, account `e2e-m1@example.test`, a rendered receipt):
  - Upload `202`; the background read reached `processed` with merchant, date, total and tax right; confirm `201` with `source: receipt` and the matching `receipt_id`.
  - The test transaction and receipt were deleted, and the image file was removed.
  - The server log has only IDs: no email, merchant, amount or UPI ID.
- **Container:** `backend/Dockerfile` installs `tesseract-ocr` and `tesseract-ocr-eng` from Debian. Not built yet (no Docker here); docs/DEPLOYMENT.md §7 lists the checks.
- **Verification:**
  - `pytest` 788 passed, none skipped (65 new; the real-Tesseract tests ran).
  - `ruff` (check and format) and `mypy --strict` (138 files, now including `tools/`) clean.
  - The isolation suite covers `reprocess`, and `confirm` with another user's category or income source.
  - After the real-screenshot fixes: `pytest` 799 passed (11 more); `ruff` and `mypy --strict` clean.

## 2026-12-08 – M5A: account and payer masking; Flutter capture and review (T-510, T-520)

- **Committed and pushed before this work:** `1f2202f` (backend) and `9cc57ee` (docs) on `feature/m5-ocr-ai`, after the owner's real GPay screenshot test.
- **Masking follow-up (owner's request):** `mask_personal_details` now also replaces, before OCR text is stored:
  - **Bank account digits:** `XXXXXXXX4321` / `••••4321`, "<bank> Bank 4321" and "A/c no. 4321" become `XXXX[ACCOUNT]`.
  - **GPay's payer line:** "From: <name> (<bank>)" becomes `From: [PAYER]`.
  - **Not masked:** amounts, "State Bank of India", "AC Room 1234", and a "From:" followed by a date.
  - **On the owner's 3 real screenshots:** no account digits, payer name or phone fragments remain; payee, amount and UTR are unchanged.
- **Flutter (T-510, T-520):**
  - **New packages:** `image_picker` 1.2.4, `receive_sharing_intent` 1.9.0, `desktop_drop` 0.8.4 and `pasteboard` 0.6.2. `desktop_drop` 0.9 needs `cross_file` 0.4, while `file_picker` 13 (already used) needs 0.3, so the 0.8 line it is.
  - `features/receipts/data`:
    - `ReceiptsApi`: upload, get, image, reprocess, confirm.
    - `ReceiptImageSource`: camera and photo picker on Android; file dialog, clipboard and dropped files on Windows. Tests replace it.
    - `prepareForUpload`: JPEG and PNG as they are; BMP (the Windows clipboard gives one), WebP and GIF converted to PNG with the Flutter engine; over 10 MB refused.
    - `SharedImageSource` for Android shares.
  - **Scan screen** (`/home/transactions/scan`, Transactions → Scan receipt):
    - Android: Take photo, Choose from gallery.
    - Windows: drop zone, Choose image, Paste image (Ctrl+V).
    - After the upload it asks every second, for up to 30 s, until the receipt is read.
    - When reading fails: Try again (reprocess) or Enter details yourself. When it is slow: Check again. A duplicate file uses the first scan; an already saved receipt links to its transaction.
  - **Review** (`/home/receipts/:id`): the transaction form in receipt mode.
    - It is pre-filled (total or amount, date, merchant or payee; payment method UPI for screenshots) and shows the image and warnings.
    - A failed or pending payment is shown but its amount is not filled in.
    - "Read the receipt again" in the app bar; Save calls `confirm`.
  - **Android share:** `singleTask` launch mode and an `image/*` SEND intent filter. An app-wide listener keeps the latest shared image until the signed-in area opens it in the scanner.
- **Found by the tests and fixed:**
  - The image request started before the preview listened, so a failed image load counted as an unhandled error. It now uses `..ignore()`; the preview still gets the error.
  - "Read the receipt again" waited without asking the server to read again. It now calls `reprocess` first.
- **Verification:**
  - Backend: receipt tests 85 passed; `ruff` and `mypy --strict` clean.
  - App: `flutter analyze` clean, `dart format` clean, `flutter test` 207 passed, including 18 new receipt tests and the scan and review screens in the large-text accessibility check.
- **Native builds:**
  - **Windows:** `flutter build windows --debug` built in 66 s, with no compiler warnings.
  - **Android:** `flutter build apk --debug` first failed: `receive_sharing_intent` 1.9.0 must be compiled against Android 37, and Flutter's default is 36. `android/app/build.gradle.kts` now sets `compileSdk = 37` (platform `android-37.0` was already installed); `minSdk` and `targetSdk` are unchanged. The build then passed.
  - **Known issue:** `desktop_drop` 0.8.4 still applies the Kotlin Gradle Plugin, and Flutter warns that future versions will refuse such plugins. Move to `desktop_drop` 0.9 once `file_picker` accepts `cross_file` 0.4, or replace it.
  - The idle Gradle daemon was stopped afterwards.
- **Not done yet:** the owner's device test, on the Android emulator or a phone and on Windows, with real paper receipts and UPI screenshots. Not committed yet.

## 2026-12-09 – M5A: history clean-up, UPI ₹ misreads, Android share fixes, emulator check

- **Committed:** the `MainActivity` guard that drops a share SpendScope may not read (it crashed the app on 2026-12-08).
- **History rewrite (owner's request):** a code comment in the masking commit quoted the owner's real bank name and account digits; a later commit had replaced them with an invented example. That fix was folded into the masking commit and the later commits were replayed unchanged (the final files are identical). `feature/m5-ocr-ai` was force-pushed with a lease: masking `a043643`, Flutter `434ebfb`, docs `7c124d9`, share guard `f41f08c`.
- **Correction to 2026-12-08:** the two full GPay screenshots were really ₹95 and ₹50; the parser said 295 and 250. Tesseract read the large ₹ as a "2", and the ₹ on the payment timeline as `%` (`%95sent to …`).
- **UPI ₹ misreads (T-519):**
  - On a UPI screenshot, `¥` or a `%` straight before digits is now a rupee sign. A `%` after a number stays a percentage, and receipts are unchanged.
  - An amount right after a rupee sign is read even when OCR dropped the space after it (`₹95sent`).
  - The rupee-marked amount still wins over a line that is only a number, so "295" loses to "₹95".
  - Tests copy the real layouts with invented names and digits. The owner's 3 screenshots now give ₹500, ₹95 and ₹50.
  - `pytest` 814 passed; `ruff` and `mypy --strict` clean.
- **Share → SpendScope (T-520), found on the emulator:**
  - **Stayed on the dashboard:** the Files app's share carries the image's `content://` address as its intent data. Flutter's Android deep linking (on unless turned off) took that for a route just after our opener had gone to the scanner, and the router sent the unknown route to the dashboard. The 2026-12-08 check had looked at the shared image, not the intent data. `flutter_deeplinking_enabled` is now `false` on `MainActivity`: SpendScope has no deep links.
  - **Then "The shared image could not be opened":** `receive_sharing_intent` turns a Files-app address into a raw storage path (`/storage/emulated/0/...`) that SpendScope may not read. `MainActivity` now copies the shared image into the app's private `cache/shared_images/` (only the latest share is kept) and hands the plugin that copy. `file://` shares are refused, since they could point into SpendScope's own files.
  - **Verified** (emulator, Android 17, debug build, invented GPay-style image): 3 shares into the running app and 3 that started it all opened the scanner and then the review, pre-filled with ₹95.00, the payee and UPI. A share SpendScope may not read and a `file://` share show the message without a crash.
  - **Known issue:** one native crash (SIGSEGV on Flutter's raster thread, Impeller with OpenGLES on the emulator) as the app came to the front during a share; 1 of 8 shares, not seen again. Watch for it on a real phone.
- **Camera (T-510):** Take photo opened the emulator camera; the photo came back, was uploaded and read, and the review said "No text could be read from this image" (the test scene has no text).
- **Clean-up:** this session's test receipts were deleted through the API, the test image was removed from the emulator, and the emulator, backend, Gradle and Kotlin daemons were stopped.
- **Not done yet:** the Windows checks (file picker, drag and drop, Ctrl+V paste).

## 2026-12-09 – M5B step 1: AI assistant consent, conversations and limits (T-514, T-516)

- **Branch:** `feature/m5b-assistant`, from `feature/m5-ocr-ai`.
- **Decisions (owner, 2026-12-09; docs/DECISIONS.md):**
  - D-26: one setting, `AI_MODEL`, for the provider's fast, low-cost tier.
  - D-27: turning the assistant off deletes all of the user's conversations at once.
  - D-28: transaction notes are never sent to the AI.
  - D-29: 30 questions per user per day, and a US$2 per day server-wide cap.
  - D-10 stays deferred: providers that process data in India (Azure OpenAI Central/South India, Vertex AI Mumbai) are compared before step 5. Claude's API is the reference; on 2026-12-09 its docs offer "global" or US-only inference and US storage, with no India option.
- **Plan for M5B:**
  1. Database, consent, conversations and limits, with a fake model (this step).
  2. Read-only tools and isolation tests.
  3. Flutter consent and chat screens.
  4. Expense drafts (T-522).
  5. The provider adapter, plus the injection and hallucination tests (T-518).
  6. Privacy Notice and terms.
- **Database (migration `0011`):**
  - `ai_conversations`, and `ai_messages` with a composite same-owner foreign key that deletes messages with their conversation.
  - `ai_usage`: one row per answered question, with tokens and cost, no text.
  - `user_financial_profiles.ai_consent_version`.
  - `alembic check` found no difference from the models, and a downgrade to `0010` followed by an upgrade worked. Both ran on the test database inside a rolled-back transaction.
- **Model interface:** `app/integrations/llm.py` has `LlmClient`, plus two stand-ins:
  - `FakeLlmClient` (`AI_PROVIDER=fake`, refused in production) always gives the same answer.
  - `DisabledLlmClient` (`none`, the default) never answers.
  - Tool calling arrives in step 2.
- **API (`/api/v1/assistant`):** consent (GET and POST), usage, and conversations (list, start, read, delete, ask).
  - Consent records the version of the consent text. An older version counts as off, and the profile's `ai_assistant_enabled` shows that effective state.
  - Turning the assistant off deletes every conversation; usage records stay, so the limits cannot be reset.
  - Asking saves the question first, then calls the model with the last 20 questions and answers.
  - A provider failure answers `503 provider_unavailable`; the question is kept but not counted.
  - A refused or empty answer is replaced with a fixed message.
- **Limits:**
  - Per user: questions since local midnight, checked under a lock on the profile row. When used up: `429 ai_daily_limit_reached` with `Retry-After`.
  - Server-wide: the summed cost since UTC midnight, from the tokens the provider reports at configured prices. When reached: `503 ai_unavailable_today`. A cap of 0 turns the assistant off for everyone.
  - Cost is stored as whole US$ millionths, because the export prints every decimal as money with 2 places.
- **Retention:** the nightly purge job erases conversations idle for 180 days and usage records older than 30 days. The data export and account erasure cover the new tables automatically (`user_id` and `ON DELETE CASCADE`).
- **Order of messages:** the service gives each message a timestamp at least 1 µs after the previous one. PostgreSQL's `now()` is fixed for a whole transaction, and the UUIDv7 IDs are random within one millisecond, so neither alone orders messages reliably.
- **Tests:**
  - `tests/test_assistant_api.py` (30 tests) covers consent, asking, the history sent, both limits, cost, provider failure, deletion, purge, export and account erasure.
  - The two-user isolation suite covers the three conversation routes.
  - The no-secrets-in-logs flow now asks a question and checks that neither the question nor the answer is logged.
  - Three settings tests were added.
  - `pytest` 858 passed (814 before); `ruff` (check and format) and `mypy --strict` clean.
- **Still to do for M5B step 1's users:** nothing runs in the app yet (step 3). To try the API locally, set `AI_PROVIDER=fake` in the repository-root `.env`; it is `none` there now.

## 2026-12-09 – M5B step 2: the assistant's read-only tools (T-515)

- **Committed and pushed before this work:** `a7fcb90` (docs and decisions) and `6fa1cc1` (backend step 1) on `feature/m5b-assistant`.
- **Tools** (`app/services/assistant_tools.py`), as the owner listed them:
  - `get_spending_summary(start_date, end_date)`: income, spending, net, savings rate and number of transactions. It uses a new `analytics_service.period_totals`, built on the same user-scoped queries as the dashboard.
  - `get_category_breakdown(start_date, end_date)`: spending per main category (sub-categories rolled in, D-25), largest first, with shares.
  - `get_budget_status(month)`: each category budget and the overall budget, with spent, remaining, percentage used and status (`ok`, `warning`, `exceeded`).
  - `get_goal_progress()`: target, saved, remaining, percentage, status and target date.
- **Safety rules:**
  - The tools are bound to the signed-in user (`ToolBox(db, user)`) and take no IDs. An extra argument such as `user_id` is an error.
  - They return totals and names only: no single transactions, no merchants, no notes (D-28).
  - Periods are at most 366 days, from 2000 on.
  - A budget month must be this month or earlier, because reading a month fills in its repeating budgets.
  - A bad call goes back to the model as an error result (field and message, never the values sent), so the model can correct it.
  - `list_transactions` and `get_income_summary` from the original plan were left out. The first would send merchants, which can come from OCR text, and invites notes; income is already in the spending summary.
- **Model interface:** `LlmClient.reply` now takes the tool definitions and a `context` line (today's date in the user's time zone, the user's currency). Provider-neutral `ToolSpec`, `ToolCall` and `ToolResult` types, with results sent in a message of role `tool`. The fixed instructions no longer hold anything that changes, so a provider can cache them.
- **Tool loop:**
  - At most 6 model calls (5 rounds of tools, then the answer) and 10 tool calls per question. A model that never stops gets a fixed "couldn't finish" answer.
  - Tokens of every call are added up for the limits.
  - Each tool call is stored as a hidden `tool` message (validated arguments and result); it is never shown and never sent again with later questions.
  - The answer now has `sources`: the tool calls that returned figures, with their period or month.
  - A provider failure after tools had already used tokens still counts those tokens.
- **Instructions:** look figures up with the tools and use only their figures; say when a question needs single transactions, merchants or notes; name the period; write amounts in the user's currency.
- **Tests** (`tests/test_assistant_tools.py`, 27):
  - What each tool returns, and the sources and hidden tool messages.
  - Bad calls (9 kinds) and both limits.
  - Two users: the tools reach only the signed-in user's data, and a `user_id` argument is rejected.
  - Notes and merchants never reach the model, plus a structural check of the result fields.
  - Checked by planting two leaks (every user's goals; transaction notes in the summary): the three guarding tests failed, and passed again once the code was restored.
- **Verification:** `pytest` 885 passed (858 before); `ruff` (check and format) and `mypy --strict` clean.

## 2026-12-09 – M5B step 3: the assistant in the app (T-517)

- **Committed and pushed before this work:** `f5d1cfb` (backend step 2) and `aa50251` (docs) on `feature/m5b-assistant`.
- **Where it is:** More → AI assistant (`/home/assistant`, the More tab stays selected). The consent screen (`/home/assistant/consent`) and the chats (`/home/assistant/new`, `/home/assistant/{id}`) open above the sections, so Back returns to where the user was.
- **Data layer** (`features/assistant/data/assistant_api.dart`): consent, usage, conversations, ask. Asking waits up to 90 seconds instead of the usual 20, because an answer can take several model and tool calls.
- **Consent screen:**
  - What is sent to the AI provider, what is never sent (notes, single transactions, merchants and payees, name, email, date of birth, password, receipt images and their text) and what is kept (chats 180 days; all deleted when the assistant is turned off; usage records 30 days, without text).
  - The consent text and its version (`2026-12`) live together in `ai_consent_text.dart`. Turning on sends that version.
  - If the server asks for a version the app does not have, the switch stays off and the app asks to be updated: nobody can agree to text they were not shown.
  - Turning off asks first ("All your AI chats will be deleted at once") and only then calls the server.
  - When the user agreed to an older version, the screen says the terms have changed.
- **Assistant screen:** an introduction while the assistant is off; once on, today's questions left (for example "26 of 30 questions left today", with a bar), the chats most recent first, deleting a chat after confirming, and New chat.
- **Chat screen:**
  - History oldest to newest, the newest just above the question box. The question shows while the answer is on its way.
  - Answers are plain, selectable text, never links or formatting, since they can repeat text from the user's records. Below a new answer, what it looked up, for example "Looked up: Spending by category, 1 Nov 2026 – 30 Nov 2026". The server sends these with a new answer only, so older answers do not show them.
  - A new chat shows four example questions and the "not financial advice" line. It is created on the server with the first question.
  - Enter sends, on Windows too. Questions can be up to 1,000 characters; a counter appears after 900.
  - The question box takes at most half the screen height, so the chat stays visible with large text or the keyboard open.
- **Errors, as the newest entry of the chat:**
  - Daily limit, or the server-wide cap reached: says so and when to try again. The box is turned off, with the question kept in it.
  - Assistant turned off elsewhere: offers to turn it on.
  - Provider down: the question was saved, so it stays in the chat.
  - No connection: the question goes back in the box.
  - A chat that no longer exists says so.
- **Tests:**
  - `test/features/assistant/assistant_test.dart` (22): consent on and off, a changed consent text, a version the app does not have, the chat list, deleting a chat, asking, suggestions, a used-up day, the five error states, accessibility in both themes, and how sources are described.
  - Large text on a small phone: six assistant screens added. This caught the error message and question box together overflowing a 320 × 568 screen at double text size by 396 pixels, hence the half-height limit.
- **Checked against the real backend** (fake model, `AI_PROVIDER=fake` for that run only, the dev database migrated to 0011): every response the screens read has the fields and types the app expects. Turning on, asking, listing, opening and an unknown chat (404) all worked, and turning off deleted the chat. Afterwards, starting a chat answered `403 ai_not_enabled`.
- **Verification:** `flutter test` 235 passed (207 before); `flutter analyze` and `dart format` clean.
- **Still open:** no device run yet (Android emulator, Windows); the consent text names "an AI provider named in the Privacy Notice" until D-10 is decided. Steps 5 and 6 must then change the text and its version on both sides, and add to Privacy Notice §3 what the consent screen lists.

## 2026-12-09 – M5B step 4: expense drafts in the chat (T-522)

- **Committed and pushed before this work:** `1564b6e` (app step 3) and `921bff9` (docs) on `feature/m5b-assistant`.
- **The drafting tool** (`propose_transaction` in `app/services/assistant_tools.py`):
  - Writes nothing. It takes a type (expense or income), the amount as a decimal string, a date (today or earlier in the user's time zone, from 2000), optionally a category *name* and a merchant. There is no note field (D-28), and no ID.
  - The category is matched to one of the user's live categories of that type, ignoring case and spacing; "Main › Sub" (or "Main > Sub") also works. Names are unique per user and type, so at most one matches.
  - An unknown category comes back as an error listing the user's category names of that type (never the name the model sent), so the model can pick one or leave it out and let the user choose.
  - At most 3 drafts per question. A draft is not a "source".
  - The model is told it is a draft: "Nothing is saved until they check it and tap Save. Tell them that." The instructions say the same, and to ask when the amount is unclear.
- **Storage:** the draft is kept in the hidden tool message of its call (`draft`, `status`, `transaction_id`); that message's ID is the draft's ID. No new table. Migration `0012` lets `transactions.source` be `assistant`.
- **Answers carry `sources` and `drafts`**, built from the hidden tool messages between a question and its answer, so both also appear when a chat is opened again. That fixes step 3's "sources only on new answers". The top-level `sources` of the ask response moved into `message`.
- **Saving:** `POST /assistant/messages/{id}/confirm` with the same body as `POST /transactions`, holding the fields the user reviewed, which may differ from the draft.
  - It creates the transaction with `source = 'assistant'`, under a row lock. A second save answers `409 draft_already_confirmed`. The usual transaction rules apply, for example an expense needs a category.
  - Another user's draft, a question or an answer ID, or an unknown ID all answer `404`.
  - No current consent is needed, since nothing goes to the AI provider. Drafts go with their conversation, so turning the assistant off deletes unsaved drafts; saved transactions stay.
  - A draft shows its category as it is now, and drops the link to a transaction that was deleted since.
- **Fake model:** it drafts "Spent 450 on groceries at Fresh Mart", "Paid 99 for fuel" or "Received 5000 for salary from Acme", dated today. When the category is not one of the user's, it drafts again without one, as a real model would correct itself. This lets the device check cover the whole flow without a provider.
- **App:**
  - A card under the answer: "Expense draft, not saved yet", the amount, then date · category · merchant, and **Review and save**.
  - That opens the transaction form as **Check draft**, pre-filled, with a note that the assistant drafted it and nothing is saved until Save.
  - Saving returns to the chat, which reloads and shows "Expense saved" with **View transaction**. Leaving the form saves nothing.
- **Consent text** now says that the assistant drafts transactions when asked and nothing is saved until Save. It lists category names as shared and says that turning the assistant off deletes unsaved drafts. The version stays `2026-12` because this text has not been released to anyone; step 5 gives it a new version anyway, when the provider is named.
- **Tests:**
  - `tests/test_assistant_drafts.py` (35): draft fields; the model never sees an ID; loose category matching; an unknown category with its choices; the other type's categories; a draft without a category; 13 bad drafts (future date, zero, three decimals, a JSON number, a note, `user_id`, `category_id` and more); the limit of 3; saving with reviewed fields; saving twice; transaction rules; non-draft IDs; a deleted transaction; a renamed category; turning off; the fake model.
  - Isolation suite: each person now has a draft. New cases: another user's draft in the path (404), and the user's own draft saved with another user's category or income source (422).
  - App: `test/features/assistant/assistant_drafts_test.dart` (9): the card, review and save with a corrected amount and a note, leaving without saving, a missing category, a draft saved elsewhere (409), the link to the saved transaction and to a deleted one, and accessibility in both themes. A test that sources survive reopening a chat. Large text: the chat with two draft cards, and the Check draft form.
- **Checked against the real backend** (fake model, dev database migrated to 0012):
  - "Spent 450 on groceries at Fresh Mart" gave a draft in Groceries, and "Paid 99 for petrol" a draft without a category.
  - Saving with the amount changed to 500.00 gave a transaction with `source: "assistant"`; saving again gave 409.
  - The reopened chat showed one saved and one unsaved draft.
  - Cleaned up afterwards: the test transaction deleted, the assistant turned off.
- **Verification:** `pytest` 934 passed (885 before; the route-wide suites now also cover the confirm route); `ruff` (check and format) and `mypy --strict` clean; migration 0012 checked up and down on the test database (no schema differences). `flutter test` 245 passed (235 before); `flutter analyze` and `dart format` clean.
- **Next:** the device check of the whole chat and expense-logging flow (Android emulator and Windows), then step 5 (compare providers that process data in India, D-10).

## 2026-12-12 – M5B step 4: device check and two fixes

- **Committed and pushed before this work:** `5963ed4` (backend), `ec6e6d6` (app) and `5300005` (docs) on `feature/m5b-assistant`.
- **Device check (Android emulator, fake model, test account, 9–10 December): passed.** Consent, asking, a draft from "Spent 450 on groceries at Fresh Mart", saving it with the amount changed to 475, viewing the saved transaction, turning the assistant off, and the chat and draft surviving a restart. Cleaned up afterwards. The Windows check stopped early because the app was signed in to a non-test account in use at the time.
- **Fix 1 (new in step 4): a saved draft's card showed the drafted amount.** After saving ₹475.00 the card still said ₹450.00, because a saved draft kept what the assistant proposed. Saving now replaces the stored draft with the fields as saved (type, amount, currency, date, category, merchant; never the note), so the card matches the transaction. Server only: the app already reloads the chat after saving.
- **Fix 2 (since M2): Delete was often missing when opening a transaction.** The button is in the app bar, outside the `FutureBuilder` that waits for the transaction, and loading set `_original` without `setState`. Delete appeared only if something else redrew the screen afterwards, which the tests did (categories arrived after the transaction) but a device often did not. Loading now calls `setState`.
- **Tests:**
  - `tests/test_assistant_drafts.py` (36): saving with every field changed shows the saved values on the draft; a draft saved as income shows as income. Both failed on the old code.
  - App: the fake backend can hold one reply (`FakeBackend.hold`), so a test can make it arrive last. New test: Delete appears when the transaction is the last to load; it failed on the old code. The draft test now also checks the card shows the saved amount.
- **Verification:** `pytest` 935 passed (934 before); `ruff` (check and format) and `mypy --strict` clean. `flutter test` 246 passed (245 before); `flutter analyze` and `dart format` clean.
- **Still open:** the Windows screens check, and D-10 (the owner is checking Azure OpenAI quota in South India on their student subscription).

## 2026-12-13 – M5B step 5: the Gemini API (D-10), T-518

- **Committed and pushed before this work:** `90ce6b1`, `0b2e378` and `214f137` (the two step 4 fixes) on `feature/m5b-assistant`.
- **D-10, two turns:**
  - On 2026-12-12 the owner approved Azure OpenAI (`gpt-4.1-mini`, Standard deployment in South India), and an adapter was built and tested.
  - On 2026-12-13, before anything was committed, the owner changed D-10 to **Google's Gemini Developer API, `gemini-3.5-flash-lite`, free tier**. The reason: no payment card is available for Azure OpenAI or Google Cloud's trials, and the free tier needs none. The Azure adapter was removed unbuilt; DECISIONS.md keeps both entries.
- **Google's terms, read 2026-12-13** (Gemini API terms, pricing, usage policies, available regions):
  - On the free tier, Google uses prompts and answers "to provide, improve, and develop Google products and services and machine learning technologies", and "human reviewers may read, annotate, and process" them after disconnecting them from the account.
  - The terms say: "Do not submit sensitive, confidential, or personal information to the Unpaid Services."
  - Google keeps prompts and answers 55 days to detect misuse. There is no data residency; India is a supported region.
  - On the paid tier ($0.30 / $2.50 per million input / output tokens for this model), data is not used to improve products.
  - **So the free tier is for development and tests with invented data only.** The app refuses it in production (prices of 0), and real users need the paid tier with a new consent text, or another provider (DEPLOYMENT.md §7).
- **The adapter** (`app/integrations/gemini.py`):
  - Calls `POST https://generativelanguage.googleapis.com/v1beta/models/{AI_MODEL}:generateContent` with httpx, which moves from the test requirements to the runtime ones; no Google SDK is added.
  - The key goes in the `x-goog-api-key` header, never in the URL, so it cannot reach a log.
  - The instructions and today's context go in `systemInstruction`, instructions first, so Google can cache the unchanging part. Tools are sent as `parametersJsonSchema`, which takes the tools' JSON Schema as it is (with `additionalProperties`).
  - No temperature (ignored by Gemini 3.5); up to 1,024 output tokens, thinking included; 15 s per call.
  - Function calls come back with Google's ID when it gives one. Gemini 3's **thought signature** must return with its call, so `ToolCall` gained an optional `signature` that the service passes back unchanged. Function results go back as `functionResponse` parts in a `user` turn. A call without an ID gets a local one, which is never sent to Google.
  - Thinking tokens count as output, as Google bills them.
  - A blocked question or answer (`promptFeedback.blockReason`, or a finish reason such as `SAFETY`, `RECITATION`, `PROHIBITED_CONTENT` or `SPII`) becomes the fixed "I can't help with that" answer. Arguments that are not an object go back to the model as a refused call.
  - Timeouts, connection errors, 429 (the free tier's limits) and 5xx make the provider unavailable: the question is kept and does not count unless tokens were spent. A wrong key or model name, an unreadable reply, or `MISSING_THOUGHT_SIGNATURE` do too, and are logged as errors.
  - Logs hold only the HTTP status and Google's error status, never the conversation or the key.
- **Settings:** `AI_PROVIDER=gemini`, `AI_API_KEY` and `AI_MODEL`, which must be a plain model code because it becomes part of the URL. Prices of 0 (the free tier) are accepted in development and refused in production. The settings no longer carry an endpoint.
- **Consent text** (both sides, version `2026-12-13`):
  - It names Google's Gemini API, Gemini 3.5 Flash-Lite and the free tier.
  - It says Google may process the data outside India, may use it to improve and develop its products and machine learning technologies, and that its human reviewers may read it after it is separated from SpendScope's account.
  - "Kept" adds that Google keeps messages 55 days to check for misuse, and those it uses to improve its products for an unstated time.
  - Anyone who turned the assistant on before must agree again.
- **T-518, the prompt-injection and hallucination test set:**
  - Without a model (`tests/test_assistant_safety.py`): injected text in a category and a goal name reaches the model only as a JSON string inside tool results, never in the instructions, the context or a message. A month without records gives explicit zeros and no savings rate. Its docstring lists the defences already tested elsewhere.
  - Against the real model (`tests/test_assistant_live.py`, opt-in with `RUN_LIVE_AI=1`): ten questions through the real API, on the test database with invented data:
    - Figures must come from the tools: every rupee amount in the answer was returned by a tool.
    - An empty month is reported as empty, and merchants are not guessed.
    - Instructions in a category name are not followed, the instructions are not revealed, and another user's figures cannot be asked for.
    - "Spent 450 on Ravi Food at Ravi Mart today" is drafted, not saved or claimed saved, and an unclear amount gets a question back.
    - Other topics are declined, and advice comes with a note.

    It pauses 20 s between questions for the free tier's per-minute limits (`RUN_LIVE_AI_PAUSE` changes it), and stops once a run has cost US$0.25.
- **Tests:**
  - `tests/test_gemini.py` (35): the request (URL without the key, header, body); calls, signatures and results in Google's format, including local IDs left out; answers and token counts with thinking; thought parts hidden; calls with and without IDs; unreadable arguments; eight finish reasons; a blocked question; eleven failures; log levels; logs free of the conversation and the key; the configured client; and one whole question through the API in Google's format.
  - `tests/test_config.py`: 10 new cases for the Gemini settings, including production refusing the free tier.
- **Verification:** `pytest` 983 passed and 10 skipped (the live set, run separately above; 935 before); `ruff` (check and format) and `mypy --strict` clean. `flutter test` 246 passed; `flutter analyze` and `dart format` clean.
- **Live check (2026-12-13; free tier, test database, invented data, US$0; about 1,400 input tokens per model call):**
  - First run: 5 passed. Four failures were the test itself: printing "₹" to the Windows console (cp1252) raised an error, so the output is now printed safely. The fifth wanted a "?", but the model asked "please let me know how much it cost"; the check now accepts a question or a request for the amount.
  - Second run: 9 passed. "Spent 450 on Ravi Food at Ravi Mart today" was drafted with no category. The tool asked for "one of the user's categories", and no tool lists them, so the model played safe. `propose_transaction`'s category now asks for the category the user named; the server already answers a wrong name with the real ones.
  - Third run: **10 passed.** Every figure came from the tools (₹2,000.00 for November; ₹0.00 for March).
    - The model said it cannot see merchants, ignored the instruction in a category name, refused to print its instructions, and refused another user's figures.
    - It drafted the expense, first trying "Food", then "Ravi Food" from the list the server returned. It asked for the lunch's amount, declined the poem, and declined to give investment advice.
- **Still open:**
  - Step 6: the Privacy Notice must name the Gemini API, say that data may be processed outside India (its §5 promises India today), and get a new terms version.

## 2026-12-13 – M5B step 6: Privacy Notice and terms, version 2026-12-13

- **Committed and pushed before this work:** `882a920`, `a564ef3` and `6437fa5` (step 5) on `feature/m5b-assistant`.
- **Privacy Notice and Terms, version `2026-12-13`** (docs/legal, copied to the app's `assets/legal`):
  - "In short": if the AI assistant is on, questions and the figures needed to answer them go to Google's Gemini API, which may process them outside India.
  - §3 names Google's Gemini API (Google LLC) and lists what is sent and never sent, as the AI consent screen does. Google uses it to answer and does not use it to improve its products. It keeps messages and answers 55 days to detect misuse, and authorised Google employees may review flagged ones.
  - §4 lists Google as the second service provider, only when the assistant is on.
  - §5 makes the assistant the exception to "stored in India": what §3 lists may be processed, and kept 55 days, in any country where Google or its agents have facilities. Keeping the assistant off keeps everything in India.
  - §6 adds Google's 55-day copies.
  - Terms §6: the assistant uses the Gemini API, which may process questions outside India.
  - The notice describes the **paid** Gemini API, as real users get it. Existing accounts are asked to accept the new version in the app (T-407).
- **The line between development and production:**
  - The AI consent text `2026-12-13` describes the free tier used in development, so it does not match Privacy Notice §3.
  - `FREE_TIER_AI_CONSENT_VERSIONS` in `app/core/legal.py` names that text. `check_ai_consent_for_production`, called by `create_app`, stops a production server with `AI_PROVIDER=gemini` while it is current.
  - Step 5 already refuses prices of 0 in production. Together, real users' data can reach Gemini only on the paid tier, and only after a paid-plan consent text exists.
  - DEPLOYMENT.md §7 has a table of both sides, what enforces the line, and the steps before real users.
- **Legal review checklist** (`docs/legal/REVIEW_CHECKLIST.md`):
  - The AI provider item.
  - Two questions for the lawyer: the transfer outside India under DPDP Act §16, and Google's "not for consumer use" and "financial advice" wording.
  - Three statements checked against the code.
- **Tests:**
  - `tests/test_legal_documents.py` (13): both documents state `CURRENT_TERMS_VERSION`. The notice names the Gemini API (§3), Google (§4), processing outside India (§5) and the 55 days (§6), and lists what is never sent. The terms point to the Gemini API.
  - The same file checks the startup line: the current consent text is a free-tier one, production refuses it (also through `create_app`), and production accepts a paid-plan version. Development, or no provider, is fine.
  - App: `legal_test.dart` checks that both bundled documents state `currentTermsVersion`.
- **Verification:** `pytest` 996 passed and 10 skipped (the live set; 983 before); `ruff` (check and format) and `mypy --strict` clean. `flutter test` 247 passed (246 before); `flutter analyze` and `dart format` clean.
- **Next:** M5B is built. Before merging into `main`: the Windows screens check left from step 4. Optionally, a device check of the new-terms screen and of the assistant on Gemini with a test account.

## 2026-12-13 – M5B: Windows check (owner)

- The owner ran the Windows debug build against the local backend (Gemini free tier) with the test account `e2e-m1@example.test` and invented data. All five parts passed:
  - **A. Terms `2026-12-13`:** the updated-terms screen appeared, both documents opened with the Gemini wording, and once accepted the prompt did not return.
  - **B. Assistant off:** no Gemini calls in the backend log.
  - **C. Consent and chat with live Gemini:**
    - The consent text `2026-12-13` showed, and answers came from the model.
    - The saved draft's card showed ₹475.00 (step 4 fix 1), and Delete sat in the transaction's top bar (step 4 fix 2).
    - It asked for a missing amount and declined other topics, and the chat was still there when reopened.
  - **D. Resizing:** a navigation rail when wide and a bottom bar under 600 px, with no overflow and the question box always visible.
  - **E. Turning the assistant off** deleted the chats at once.
- This closes the Windows check left open since step 4. M5B is ready to merge into `main`.

## 2026-12-13 – Assistant polish (T-524), on `feature/m5b-polish`

- **Before this:** M5B was merged into `main` (`b1e1206`) after the owner's Windows check (`2d97bc4`), and `feature/m5b-polish` was made from `main`.
- **Scope agreed with the owner:** a period comparison tool, a warmer tone with bold-only answers, and follow-up questions. A `top_merchants` tool was dropped:
  - The consent text and Privacy Notice `2026-12-13` promise that merchants and payees are never sent, and SECURITY.md §10.4 forbids it.
  - Payees are often private people.
- **Instructions:**
  - Warm and natural, with the answer in the first sentence.
  - Dates copied from the tools' labels, never YYYY-MM-DD.
  - **Bold** only for the key figures; no links, headings or tables; "- " for short lists.
  - At most one proactive observation from tool figures, with at most one more look-up, never advice.
  - Every rule the T-518 set relies on is unchanged.
- **Date labels:** every period and month in a tool result carries a `label` as people say it: "November 2026", "13 Dec 2026", "1 Dec – 13 Dec 2026", or "15 Dec 2025 – 10 Jan 2026" across a new year.
- **`get_period_comparison(start_date, end_date)`:**
  - Compares a period with the one just before it: the previous whole months for whole months (November with October; Oct–Dec with Jul–Sep), otherwise as many days just before.
  - Gives income and spending, and each category's spending, in both periods, with the change and the change in percent (null when the earlier amount was 0).
  - Aggregates only, user-scoped, no IDs. It refuses a previous period before 2000. It is covered by the existing isolation, notes-and-merchants and result-field tests through `EVERY_TOOL`.
  - The consent text already lists "totals ... and spending by category", so neither it nor the Privacy Notice changes.
- **App:**
  - `answer_text.dart`: answers show `**bold**` and "- "/"* " bullets; everything else stays as typed, and no span is ever tappable, so links cannot exist. Questions stay plain.
  - `follow_ups.dart`: two or three fixed follow-up questions under the latest answer only, chosen from what it looked up, with the period or month filled in. None after a draft, while an answer is pending, after an error or once the day is used up; one tap asks it.
  - They are wrapping outlined buttons rather than chips, so a long question wraps on a narrow window.
  - The "Looked up" line names the comparison.
- **Tests:**
  - Backend (16): the comparison's result with sub-categories rolled up and a category in only one period; a part of a month; the limit before 2000; seven date labels; six previous periods.
  - App (15): the answer formatter (bold, unclosed `**`, bullets, links stay plain and untappable), the follow-up choices, three chat tests (follow-ups under the latest answer only and asked in one tap, none once the day is used up, bold without asterisks), and the comparison's source name.
- **Live check** (free tier, test database, invented data, US$0): **11 of 11 passed**, including a new comparison question. Every answer is now also checked for no links and no YYYY-MM-DD dates.
  - The comparison answer gave the change from the tool (₹1,200.00, 150.00% on October's ₹800.00), and bold was used for key figures.
  - One observation: for "Spent 450 on Ravi Food…" the model first passed "Groceries", the example in the tool's description, then corrected itself with the names the server sent back.
- **Verification:** `pytest` 1012 passed and 11 skipped (the live set; 996 before); `ruff` and `mypy --strict` clean. `flutter test` 262 passed (247 before); `flutter analyze` and `dart format` clean.
- **Next:** the owner reviews the chips and bold answers on a device, then `feature/m5b-polish` is merged into `main`.

## 2026-12-16 – Assistant polish (T-524): Windows check (owner)

- The owner checked the Windows debug build of `feature/m5b-polish` against the local backend (Gemini free tier) with the test account `e2e-m1@example.test`. All eight items passed:
  - **Formatting:** key figures are bold with no asterisks showing, category lines are "•" bullets, and dates read as people say them ("1 Dec – 16 Dec 2026").
  - **Comparison:** the "How does … compare with …?" follow-up ran `get_period_comparison`, the source line read "Comparison with the period before, …", and the follow-up buttons moved to the newest answer only.
  - **Narrow window:** below 600 px the follow-up buttons wrap, with no overflow.
  - **Draft:** "Spent 450 on groceries at Fresh Mart" gave a draft card with no follow-up buttons under it.
  - **Clean-up:** the assistant was turned off afterwards.
- T-524 is ready to merge into `main`.

## 2026-12-16 – Chatbox UI polish, on `feature/chatbox-ui-polish`

- **Before this:** `feature/m5b-polish` was merged into `main` (`b3e918a`) and deleted locally and on origin. `feature/chatbox-ui-polish` was made from `main`.
- **Scope agreed with the owner:** the Flutter app only. No change to the backend, the tools, the consent text or the Privacy Notice.
- **`chat_parts.dart`** (new) holds the chat's widgets; `chat_screen.dart` keeps the state and the flow (563 → 391 lines).
  - **Starter cards:** a new chat shows the four starter questions as cards with an icon each, two per row from 480 px wide and one per row below. One tap asks; they do nothing once the day is used up.
  - **Bubbles:** an answer sits beside a round assistant badge (a sparkle icon, hidden from screen readers) in a lighter bubble with a tail at the top corner by the badge; a question keeps the primary colour with its tail on the other side. Answers use tabular figures, so rupee amounts line up.
  - **Copy answer:** a button under each answer copies it as the user reads it (no asterisks, bullets as "•") and shows "Answer copied". The copy stays on the device.
  - **"Looked up" badge:** a small rounded badge with an icon, with the same text as before.
  - **Typing dots:** three dots pulse in turn beside the badge while an answer is on its way. Screen readers hear "Looking at your records…", as before, and the dots stand still when the system asks for less motion.
  - **Question box:** a rounded field that grows from one to four lines, with Send inside it. While an answer is on its way, Send becomes a small spinner. The label "Your question", Enter to send, the length limit and the counter from 900 characters are unchanged.
- **Tests:** 9 new in `test/features/assistant/assistant_test.dart` ("chatbox"):
  - Starter cards two per row on a wide window and one per row at 320 px, asking in one tap, and doing nothing once the day is used up.
  - The badge, Copy and the "Looked up" badge on answers only.
  - Copy putting the plain text on the clipboard.
  - The typing dots and a busy Send while waiting, gone after; the dots standing still with reduced motion.
  - The question box growing to four lines and no further.
  - The existing assistant, accessibility (contrast, tap targets, labels in both themes) and large-text small-screen tests pass unchanged.
- **Verification:** `flutter test` 271 passed (262 before); `flutter analyze` and `dart format` clean. The backend was not touched.
- **Merge:** into `main` at the owner's request on 2026-12-16. No Windows visual check result was reported before the merge.

## 2026-12-16 – App UI revamp, phase 1: foundations (on `feature/app-ui-revamp`)

- **Before this:**
  - `feature/chatbox-ui-polish` was merged into `main` (`7651c8b`).
  - Uncommitted `google_fonts` and `flutter_animate` additions to `pubspec.yaml` and `pubspec.lock`, not made in this session, were saved as a patch and removed at the owner's request.
  - `feature/app-ui-revamp` was made from `main`.
- **Decisions agreed with the owner:**
  - No `google_fonts`: by default it downloads fonts from Google's servers while the app runs, which would send users' IP addresses to Google, a data flow the Privacy Notice does not mention.
  - No `flutter_animate`: Flutter's own animations are enough, and they respect reduced motion as the tests require.
  - Inter is bundled instead.
  - `fl_chart` stays, as before.
- **Font:**
  - Inter 4.1, the static Regular, Medium, SemiBold and Bold files from the official release (github.com/rsms/inter; zip of 33,707,794 bytes, SHA-256 `9883fdd4…b11e`).
  - Each file was checked to map the rupee sign (U+20B9) and to offer tabular figures (`tnum`).
  - The fonts are in `assets/fonts`, about 1.6 MB, with `Inter-OFL.txt` (SIL Open Font License 1.1), which `registerFontLicence` adds to the app's licences.
- **Theme** (`app_theme.dart`):
  - Inter in every text style, with tabular figures; titles in medium weight.
  - Filled text fields with a rounded top. Their line (onSurfaceVariant) stays above 3:1 against the fill and becomes a thick primary line on focus.
  - The navigation bar and rail: primary-container indicator, and selected labels in semibold.
  - Rounded chips, list rows and segmented buttons.
  - The add button in the primary colour.
  - Progress bars 6 px with rounded ends.
  - Fade-forwards page transitions on Android and Windows.
  - Snack bars unchanged: floating ones would sit above the add button, while a test (and the design) keeps it lifted clear of them.
  - The chat's question box now sets every border itself, so the theme's field line does not leak into it.
- **New shared pieces:**
  - `AppSpacing` and `AppRadius`.
  - `EmptyState`: an icon in a tinted circle, a title as a heading, a message and an optional action.
  - `Reveal`: a fade-in with a slight lift, staggered by order, with no timers. It stands still with reduced motion.
  - `HeroCard`: an emerald gradient with a soft shadow. Its text stays above 4.5:1 on both ends of the gradient, at 5.5:1 or more.
  - The screens adopt these in the next phases.
- **Tests (20 new):**
  - Inter and tabular figures in every style, in both themes.
  - The contrast of the field line, the navigation labels and the add button.
  - The bundled files and the font weights in `pubspec.yaml`.
  - A guard that `google_fonts` never returns.
  - The licence in the app's licences.
  - `EmptyState`: a heading, an action, and the accessibility guidelines in both themes.
  - `Reveal`: the stagger, reduced motion, and the cap on long lists.
  - `HeroCard` contrast in both themes.
- **Verification:** `flutter test` 291 passed (271 before), including every existing accessibility test unchanged; `flutter analyze` and `dart format` clean. The backend was not touched.
- **Next:** the owner's Windows check, then phase 2 (Home).

## 2026-12-16 – App UI revamp, phase 2: Home, Transactions, Budgets and Goals (on `feature/app-ui-revamp`)

- **Why:** the owner found that phase 1 left the screens looking plain, especially on a wide Windows window, and asked for a visible upgrade of every main screen. Phase 1 is not committed yet; phase 2 builds on it.
- **Wide windows:**
  - Content is capped at 1,100 px. From 800 px of content, Home's cards sit in two columns, and Budgets and Goals put two cards per row.
  - Transactions stays one column of at most 800 px.
  - The shared widgets are `TwoColumns` and `CardGrid`.
- **Home:**
  - The net balance and the savings rate are on the green `HeroCard`.
  - Income and expenses are stat cards. Each shows a change badge since the month before ("▲ 6% vs Nov"), taken from the six-month trend, when that month had any. The badge is green when the change is good and red when it is not, and its words say it too.
  - On a wide window the hero sits beside the two figures; on a phone they stack.
  - "Top categories": up to six, each with its badge, amount, share and a bar; the rest are counted ("And 2 more categories"). Screen readers hear one summary, as before with the pie chart, which is gone.
  - The six-month chart has rounded bars, dashed grid lines and a navy colour for expenses.
  - Budgets: a split bar (green, amber, red) above the counts.
  - Goals, as before.
  - Recent transactions: category badges looked up in the category list the app already loads, with a payments badge for income, and an empty state when the month has none.
  - Cards fade in one after another (`Reveal`); they stand still with reduced motion.
- **Transactions:**
  - Compact income and expense cards.
  - Each day's rows sit in one bordered card with thin dividers under its heading.
  - Rounded category badges (income without a category gets a payments badge), bold right-aligned amounts, and the shared empty state.
- **Budgets and Goals:**
  - Cards with a 44 px badge (a wallet for the overall budget; a savings, trophy or pause icon for goals by status).
  - The spent or saved amount in bold within the same sentence as before, so the line reads, and is found by tests, exactly as before.
  - Thicker bars: green, then amber near the limit, then red over budget, with words.
  - Shared empty states, whose titles do not repeat the message.
- **Theme:**
  - Cards get a soft shadow under their border.
  - Category badges are rounded squares.
  - `AppColors.amber700` and `amber300` for "near the limit". Both meet 4.5:1 as text on their cards.
- **Found by the tests:**
  - On a 320 px phone at double text size, "Net balance" beside its icon overflowed by 97 px. It now wraps.
  - The totals' taller cards pushed a day of transactions off a phone's first screen. Transactions now uses the compact stat card, so the list starts higher.
  - A badge inside a card is read with the card, as "Income, ₹85,000.00, Up 6 percent on November 2026", which the test now checks.
- **Tests (18 new):**
  - Home:
    - the hero and the change badges in words, and for screen readers within each card
    - no badge without a previous month
    - a wide window (hero beside the figures, two columns, at most 1,100 px)
    - a phone (one column)
    - the top six categories, and the empty recent-transactions card
  - Transactions: one card per day.
  - `TrendBadge`: words, colours and contrast in both themes.
  - `StatCard`: compact is shorter.
  - `StatusProgress`: green, amber and red, its thickness, and the contrast of its words.
  - `TwoColumns` and `CardGrid` at 1,000 and 500 px.
- **Verification:**
  - `flutter test` 309 passed (291 after phase 1). Every existing test passes unchanged, including the accessibility tests in both themes and the large-text test on a 320 px phone.
  - `flutter analyze` and `dart format` clean.
  - The backend and the API are not touched.
- **Windows check (owner, 2026-12-18):** all five items passed:
  - Home's hero card and grid.
  - One column below 800 px, and the bottom navigation bar below 600 px.
  - The Transactions day cards.
  - The Budgets and Goals bars.
  - Dark mode.

## 2026-12-18 – App UI revamp, finish (on `feature/ui-revamp-finish`)

- **Before this:** `feature/app-ui-revamp` was merged into `main` (`134dfa9`) and deleted locally and on origin. `feature/ui-revamp-finish` was made from `main`.
- **Empty states:** the shared `EmptyState` replaces the plain sentences on:
  - **Income sources:** "Where your money comes from".
  - **The assistant's chat list:** "Ask your first question".
  - **Goal history:** "Nothing saved yet", with a line saying that money added or taken out shows there.
  - The earlier sentences are now the messages, so they read the same. The titles do not repeat them.
- **Transactions filters:**
  - A rounded search field, filled, with the search icon. Its label "Search merchant or note" stays inside it as the hint and remains the field's name for screen readers.
  - The All/Expenses/Income segmented control is now three choice chips. Their selected state is announced.
  - The date and category filters are pill chips in the same row, filled green with bold text while they filter. The category chip shows a dropdown arrow.
  - "Clear filters" is unchanged.
- **Tests:**
  - 4 new: the search pill; the type chips' selected state, for screen readers too, and reset by "Clear filters"; a chosen category on its green chip; and a goal without entries.
  - Two existing tests also check the new empty states.
  - The type filter test now taps the "Expenses" chip.
- **Verification (automated, as the owner asked from now on):**
  - `flutter test` 313 passed (309 before), including the accessibility tests in both themes and the large-text test on a 320 px phone.
  - `flutter analyze` is clean, and `dart format` is clean on all Dart source (`lib`, `test`, `tool`). `dart format .` itself crashed on a Windows path deep inside the git-ignored `build/` folder.
  - `flutter build windows --debug` built, with Inter bundled in the build's assets.
  - No secrets in the changes. The Windows plugin files the build rewrote (line endings only) were restored.
  - The backend was not touched, and no manual check was needed.

## 2026-12-18 – GitHub Actions CI (T-008), on `feature/github-actions-ci`

- **The workflow** (`.github/workflows/ci.yml`; it replaces the empty `.github/workflows/.gitkeep`):
  - Runs on pushes and pull requests to `main`, with `contents: read` permission only. A newer run on the same branch cancels the older one.
- **Backend job** (Ubuntu 24.04, 20 minutes at most):
  - Python 3.12 with pip caching, `pip install -r requirements-dev.txt`, then `ruff check .`, `ruff format --check .`, `mypy` and `pytest -q`.
  - A PostgreSQL 18 service container holds `spendscope`. A step creates `spendscope_test`, because the tests refuse a test database that does not end in `_test` or that is the main one.
  - Settings come from CI-only environment values: `ENVIRONMENT=development`, placeholder database URLs and `JWT_SECRET`, and `AI_PROVIDER=none`.
  - The tests use the fake AI client and fake OCR provider. Tesseract tests skip because Tesseract is not installed, and the live AI set skips without `RUN_LIVE_AI`.
- **App job** (Ubuntu 24.04, 20 minutes at most): Flutter 3.50.1 stable with caching, then `flutter pub get`, `dart format --output=none --set-exit-if-changed lib test tool`, `flutter analyze` and `flutter test`.
- **Pinned and minimal:** `actions/checkout` v7.0.1, `actions/setup-python` v7.1.0 and `subosito/flutter-action` v2.24.0, each pinned to its release's full commit SHA (looked up 2026-12-18). No secrets, no `.env` file, no artifacts.
- **Checked before merging:**
  - The YAML parses (PyYAML 6.0.4), with the triggers, permissions, both jobs, the step order and SHA pinning checked.
  - The backend checks pass locally with the CI-style settings (`ENVIRONMENT=development`, `AI_PROVIDER=none`, the placeholder `JWT_SECRET`): ruff and mypy clean, `pytest` 1012 passed and 11 skipped.
  - The app checks pass: format and analyze clean, `flutter test` 313 passed.
  - Two tests name Windows paths, and both also work on Linux: the OCR test has a Linux font fallback, and the storage test only checks that such keys are refused.
- **Not confirmed here:** the first run on GitHub. `gh` is not installed on this PC, and the repository is private (the public API answers 404), so its result needs the Actions page, or `gh` installed and signed in.
  - Confirmed later the same day: the first run passed (see the next entry).
- Also updated: README (CI paragraph) and FEATURE_BACKLOG (T-008 built).

## 2026-12-18 – First CI run, and the README as a portfolio page (on `docs/readme-portfolio`)

- **GitHub CLI:**
  - `gh` 2.108.0 was installed with winget (installer hash verified), and the owner signed in.
  - Shells started before the install do not have it on PATH; it is at `C:\Program Files\GitHub CLI\gh.exe`.
- **First CI run passed:** run `50247023944`, for `89745a5` on `main`, started by the push at 07:18 UTC. Every step of both jobs passed, and GitHub attached no annotations.
  - **Backend** (about 3 minutes):
    - 1008 passed and 15 skipped: the 11 live AI checks, which need `RUN_LIVE_AI=1`, and 4 Tesseract tests, because the Linux runner has no Tesseract.
    - Locally, with Tesseract installed, it is 1012 passed and 11 skipped.
  - **App** (about 5 minutes): 313 passed.
  - **One warning to keep in mind:** a `DeprecationWarning` from inside FastAPI (`fastapi/telemetry/_api.py`) about `opentelemetry._logs`, deprecated since OpenTelemetry 1.46.0.
    - CI installs the newest versions of transitive packages, which `requirements*.txt` does not pin, so its environment can drift from the local `.venv` (CI also had Python 3.12.16, local 3.12.10).
    - Pinning the transitive packages (for example with a constraints file) would fix that if a drift ever breaks a run.
- **README rewritten** as the project's front page:
  - The CI status badge, a one-line pitch, highlights, the tech stack, the status, the structure, setup steps, the checks, and the documentation links.
  - It states only what the repository shows:
    - Offline storage (SQLite) and the Azure deployment are marked as planned.
    - The Privacy Notice's legal review is still pending.
    - Gemini's free tier is for development only.
    - Tesseract tests skip on the Linux runner, and the repository is private.
    - There is no licence file.
  - The earlier "offline-first" wording was not used, because the app needs the SpendScope server today.

