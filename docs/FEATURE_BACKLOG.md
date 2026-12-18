# SpendScope Feature Backlog and Roadmap

| | |
|---|---|
| Status | Draft for review |
| Version | 0.3 (review decisions applied 2026-11-30; M0 Flutter status and D-15 approval recorded 2026-12-02; see [DECISIONS.md](DECISIONS.md)) |
| Date | 2026-12-02 |
| Source | Feature IDs from [PRD.md](PRD.md) |

Priority: **P0** must have for the milestone, **P1** should have, **P2** nice to have.
Size: **S** ≤ 2 days, **M** 3–5 days, **L** 1–2 weeks (solo developer estimates, including tests).

## 1. Roadmap

Estimates assume one developer part-time to full-time; treat them as ranges, not commitments.

| Milestone | Goal | Contents | Estimate |
|---|---|---|---|
| **M0 – Foundations** | Backend skeleton ready for features; Flutter project created once Android Studio is ready | Pinned dependencies, config, DB session, Alembic, error format, logging, test DB, CI; Flutter init with Android + Windows, theme, router, API client | 1–2 weeks |
| **M1 – Accounts** | Users can register, log in, onboard | F-01, F-02, F-03 | 2 weeks |
| **M2 – Core tracking** | Daily manual tracking works on both platforms | F-06, F-07, F-04, F-05 | 2–3 weeks |
| **M3 – Planning and insight** | Budgets, goals, dashboard | F-08, F-09, F-10, F-11 | 2–3 weeks |
| **M4 – MVP hardening and release** | Usable private/closed beta (public release waits for T-505, see D-21) | F-12, F-14, security checklist, hosting (D-12), Android release build, Windows installer (MSIX) | 2 weeks |
| **M5 – Phase 2a** | **M5A** receipt and UPI screenshot scanning; **M5B** AI assistant (moved up by the owner, 2026-12-08) | M5A: F-20, F-21 (T-508 – T-510, T-519 – T-521; OCR with Tesseract on our server, D-09; images only at first). M5B: F-27 (T-514 – T-518, T-522, the AI part of T-523) | 6–8 weeks |
| **M6 – Phase 2b** | Automation and communication | F-22 recurring, F-25/F-26 email + preferences, F-28 budget alerts, email verification and password reset (**public release gate**) | 3–4 weeks |
| **M7 – Phase 2c** | Reports | F-23, F-24, F-29 | 2–3 weeks |
| **Later** | Future enhancements | F-40 – F-56 | — |

MVP (M0–M4) is roughly 9–12 weeks; Phase 2 roughly another 11–15 weeks.

**Status (2026-12-04):** M0 Flutter work is complete (T-010, T-011, T-013). M0 backend work is complete except CI (T-008, needs a GitHub remote) and the Dart `Money` type (T-012). Local PostgreSQL 18.7 is installed. M1 is complete (T-101 – T-110, plus the consent record, migration 0003), merged into `main` and verified on the Android emulator. M2 is complete (T-201 – T-208, plus T-012), verified on the Android emulator and the Windows desktop app, and merged into `main`. M3 is complete (T-301 – T-306), verified on the Android emulator and Windows, and merged into `main`. M4 is in progress on `feature/m4-release`: T-304 (carried over from M3), T-401, T-402, T-407 and T-409 are done. T-409 still needs the owner's lawyer review before external users; see `docs/legal/REVIEW_CHECKLIST.md`. Details in [DEVELOPMENT_LOG.md](../DEVELOPMENT_LOG.md).

**Status (2026-12-08):** M4 is merged into `main` (the signed Android bundle was verified first). The T-404 hosting scaffolding is merged too; the live Azure deployment waits until after M5, so M5's migrations are built and tested locally first. M5A is in progress on `feature/m5-ocr-ai`. On the server, T-508 (upload and private storage), T-509 (Tesseract reading and the receipt parser), T-519 (UPI screenshots) and the server part of T-521 are done; the Flutter capture and review screens (T-510, T-520) are built and wait for the owner's device test with real paper receipts.

**Status (2026-12-09):** M5A's Android checks passed on the emulator (share, gallery, camera); the Windows check is the owner's. M5B started on `feature/m5b-assistant` with decisions D-26 – D-29, in six steps: (1) database, consent, conversations and limits with a fake model — done; (2) read-only tools and isolation tests — done; (3) Flutter consent and chat screens — done; (4) expense drafts (T-522) — done; (5) the real provider adapter, after comparing providers that process data in India (D-10), and the injection and hallucination tests (T-518) — built 2026-12-13 with Google's Gemini API on its free tier (D-10), live check passed 10 of 10; (6) Privacy Notice and terms — done 2026-12-13 (version `2026-12-13` names the Gemini API and processing outside India).

**Public release gate (D-21):** email verification and password reset (T-505) must be complete before SpendScope is released publicly. The email-sender interface and outbox (T-504) are prerequisites. Since 2026-12-08 they are in M6, after receipts and the AI assistant; pull T-504 and T-505 forward if a public launch is wanted sooner.

## 2. What to build first

1. **M0 backend foundations: done (2026-12-02),** apart from CI (T-008, built 2026-12-18).
   1. Pinned `requirements.txt`; development tools in `requirements-dev.txt`.
   2. `core/config.py` (Settings from env), `core/database.py`, Alembic.
   3. Error handling (problem+json), request ID and logging middleware.
   4. Test setup against the local PostgreSQL test database `spendscope_test`.
2. **Auth (M1 backend)**: users, refresh tokens, register/login/refresh/logout, `get_current_user`, two-user isolation test helpers. Everything else depends on this.
3. **Categories → transactions (M2 backend)**: the core data the rest of the product reads.
4. **Flutter M0: done.** `frontend/spendscope_app` exists with Android and Windows targets, the app shell (theme, routing, state, API client foundation), the welcome screen and auth placeholders. The real auth screens are built against the M1 backend (T-108). Windows builds still need the Visual Studio C++ workload.
5. Then budgets, goals and the dashboard.

## 3. Backlog

### M0 – Foundations

| ID | Item | Pri | Size | Notes |
|---|---|---|---|---|
| T-001 | Pin backend dependencies | P0 | S | **Done** 2026-12-02. Runtime pins in `requirements.txt` (FastAPI 0.165.0, SQLAlchemy 2.1.9, Pydantic 2.14.4, pydantic-settings 2.16.3, Alembic 1.20.1, psycopg 3.3.9, Uvicorn 0.55.0); pytest 9.2.0, httpx 0.29.0, ruff and mypy in `requirements-dev.txt` |
| T-002 | Settings module with env validation | P0 | S | **Done** 2026-12-02. `core/config.py`; secrets masked; weak `JWT_SECRET` refused outside development |
| T-003 | Database engine/session + `get_db` | P0 | S | **Done** 2026-12-02. `core/database.py`; sessions in UTC; services commit |
| T-004 | Alembic setup with naming conventions | P0 | S | **Done** 2026-12-02. URL from settings, naming convention in `models/base.py`, files named `<rev-id>_<slug>.py`; no migrations yet |
| T-005 | Problem+json error handlers, request ID middleware, redacting logger | P0 | S | **Done** 2026-12-02. `core/errors.py`, `core/logging.py` |
| T-006 | `/api/v1` router + readiness endpoint | P0 | S | **Done** 2026-12-02. `GET /api/v1/health/ready`; `/health` unchanged |
| T-007 | Test fixtures: test DB, transactional rollback per test, API client, user factory | P0 | M | **Done** 2026-12-02. The `user_factory` fixture was added with the `users` table on the M1 branch; it uses a placeholder password hash until T-102 |
| T-008 | GitHub Actions CI (lint, type check, tests) (**built** 2026-12-18: `.github/workflows/ci.yml`, a backend job with PostgreSQL 18 and an app job, on pushes and pull requests to `main`, no secrets) | P1 | S | done |
| T-009 | Ruff + mypy configuration | P1 | S | **Done** 2026-12-02. ruff 0.17.6 and mypy 2.4.1 (strict, pydantic plugin) configured in `backend/pyproject.toml` |
| T-010 | Flutter project init (Android + Windows) | P0 | S | **Done** 2026-11-30. Runs on the Android emulator; Windows build waits for the VS C++ workload |
| T-011 | Flutter app shell: theme, go_router, Riverpod, Dio client, env config | P0 | M | **Done** 2026-11-30. Light/dark Material 3 themes, routing, Riverpod, Dio base client (no requests yet), `API_BASE_URL` dart-define |
| T-012 | `Money` type in Dart over `Decimal`, formatting by locale | P0 | S | **Done** 2026-12-04. `core/money/money.dart`: exact arithmetic, en-IN grouping (₹1,00,000.00), input parsing with the API's limits; `decimal` 3.2.7 |
| T-013 | Welcome screen and login/registration placeholders (no authentication) | P0 | S | **Done** 2026-12-02. Responsive (phone and desktop widths), accessibility checks in widget tests |

### M1 – Accounts (F-01, F-02, F-03)

| ID | Item | Pri | Size |
|---|---|---|---|
| T-101 | users, refresh_tokens, profiles, notification_preferences tables (**done** 2026-12-02: migrations `0001_users`, `0002_account_tables`) | P0 | S |
| T-102 | Password hashing + policy + common-password list (**done** 2026-12-02: Argon2id, rehash check, timing-safe dummy verification, length policy, SecLists top-100k common-password check; HIBP range API optional for later) | P0 | S |
| T-103 | Register / login / refresh / logout / logout-all endpoints (**done** 2026-12-02; see API_DOCUMENTATION.md §3.1–3.3a) | P0 | M |
| T-104 | `get_current_user`, route protection test (all routes 401 without token) (**done** 2026-12-02 with T-103: `get_auth_context` in `api/deps.py`, `tests/test_route_protection.py`) | P0 | S |
| T-105 | Rate limiting on auth endpoints (**done** 2026-12-02: login and register, in memory per process; see SECURITY.md §8) | P0 | S |
| T-106 | `/users/me`, profile GET/PATCH, onboarding complete (**done** 2026-12-02; see API_DOCUMENTATION.md §3.4–3.5) | P0 | S |
| T-107 | Default categories created at registration (**done** 2026-12-02: migration `0004_categories`, 18 expense and 7 income categories; see DATABASE.md §4.6) | P0 | S |
| T-108 | Flutter: secure token store, auth interceptor with refresh, login/register screens (**done** 2026-12-02: `flutter_secure_storage`, single-flight refresh, start-up session restore, router guard) | P0 | M |
| T-109 | Flutter: onboarding flow (currency, locale, time zone pre-filled INR / en-IN / Asia/Kolkata; optional profile; optional income sources; optional first budget) (**done** 2026-12-02 for currency, region and the optional profile; the income-source and first-budget steps are added with T-202 and T-301) | P0 | M |
| T-110 | Change password (**done** 2026-12-02: `POST /auth/change-password`, other sessions revoked, per-account lockout, Flutter screen) | P1 | S |

### M2 – Core tracking (F-04 – F-07)

| ID | Item | Pri | Size |
|---|---|---|---|
| T-201 | Categories CRUD with archive rule (**done** 2026-12-02; see API_DOCUMENTATION.md §3.5a) | P0 | S |
| T-202 | Income sources CRUD (**done** 2026-12-02: migration `0005_income_sources`; see API_DOCUMENTATION.md §3.5b) | P0 | S |
| T-203 | Transactions model, composite FKs, indexes (**done** 2026-12-04: migration `0006_transactions`; see DATABASE.md §4.7) | P0 | S |
| T-204 | Transactions CRUD, filters, cursor pagination, idempotency key (**done** 2026-12-04; see API_DOCUMENTATION.md §3.6–3.7; CSV export stays with T-401) | P0 | M |
| T-205 | Two-user isolation tests for every endpoint (**done** 2026-12-04: `tests/test_isolation.py`, self-checking against the app's routes; see SECURITY.md §4) | P0 | S |
| T-206 | Flutter: transaction list (grouped by day), filters, search (**done** 2026-12-04) | P0 | M |
| T-207 | Flutter: quick-add form (Android FAB, Windows Ctrl+N), edit, delete with undo (**done** 2026-12-04; undo recreates the transaction) | P0 | M |
| T-208 | Flutter: category and income source management (**done** 2026-12-04; drag-to-reorder not yet) | P1 | S |

### M3 – Planning and insight (F-08 – F-11)

| ID | Item | Pri | Size |
|---|---|---|---|
| T-301 | Calendar-month budgets: one row per category per month, partial unique indexes, repeat-monthly carry-forward with `ON CONFLICT DO NOTHING`, computed status, concurrency test for duplicate creation (**done** 2026-12-04, backend: migration `0007_budgets`; see API_DOCUMENTATION.md §3.8. The Flutter screen is T-306) | P0 | M |
| T-302 | Savings goals + contributions (**done** 2026-12-04: migration `0008_savings_goals`; see API_DOCUMENTATION.md §3.9) | P0 | M |
| T-303 | Analytics: dashboard, by category, 6-month trend (**done** 2026-12-04; see API_DOCUMENTATION.md §3.10) | P0 | M |
| T-304 | Monthly summary endpoint (**done** 2026-12-04; see API_DOCUMENTATION.md §3.10a) | P1 | S |
| T-305 | Flutter: dashboard with charts (fl_chart) (**done** 2026-12-04: the first screen after sign-in, per PRD §6 step 8) | P0 | M |
| T-306 | Flutter: budgets and goals screens (**done** 2026-12-04, with goal detail: add, withdraw and remove entries) | P0 | M |

### M4 – MVP hardening and release (F-12 – F-14)

| ID | Item | Pri | Size |
|---|---|---|---|
| T-401 | CSV export with formula-injection escaping (**done** 2026-12-04; Flutter: More → Export transactions (CSV), saved with `file_picker`; see API_DOCUMENTATION.md §3.11) | P0 | S |
| T-402 | Full data export and account deletion (**done** 2026-12-04: JSON export, password-confirmed deletion with a 30-day grace period, purge job; Flutter: More → Download all my data, Delete account; see API_DOCUMENTATION.md §3.4a) | P0 | M |
| T-403 | Security checklist pass (SECURITY.md §11) (**done** 2026-12-05: two fixes, exponent money strings and the missing per-account limit; results in SECURITY.md §11) | P0 | S |
| T-404 | Hosting setup, HTTPS, managed PostgreSQL, backups (scaffolding **done** 2026-12-08; the live deployment is deferred until after M5, owner's decision: D-12 Azure Central India, PostgreSQL 18; `backend/Dockerfile`, `scripts/Deploy-Api.ps1` (migrations run and must succeed before the API switches versions), docs/DEPLOYMENT.md (secrets, nightly purge job, 35-day backups with a restore test, 90-day logs), proxy-aware rate limits, TLS-only database in production, JSON logs from the purge job, Privacy Notice §4–§6; the deployment itself is the owner's step) | P0 | M |
| T-405 | Android release config (signing outside repo, no cleartext, backup exclusions) (**done** 2026-12-05: application ID `in.spendscope.app`; release signing from the git-ignored `android/key.properties`, falling back to the debug key; HTTPS enforced in the app's HTTP client, because Flutter ignores Android's cleartext setting; new launcher icons, adaptive with a monochrome layer). The upload key itself is created by the owner (frontend README). | P0 | S |
| T-406 | Windows packaging (MSIX) (in progress: icon, logo and `msix_config`; `msix` 3.18.0 added; an unsigned package builds with the right identity and capabilities. Signing with the owner's own test certificate (`windows/packaging/New-TestCertificate.ps1`) and a test install are the owner's steps.) | P1 | S |
| T-407 | Privacy notice and terms screens (**done** 2026-12-05: documents bundled from `docs/legal` and readable signed in or out; 18+ and terms boxes at sign-up; existing accounts must accept version `2026-12` before using the app; `POST /users/me/terms`, migration `0009`) | P0 | S |
| T-408 | Accessibility and responsive layout pass (**done** 2026-12-05: `test/accessibility/` opens 18 screens at 2x text on a 320 x 568 phone; fixed amount rows, the month switcher, dialogs that could not scroll, and dialog button contrast) | P1 | S |
| T-409 | Write the terms of use and privacy notice (DPDP Act 2023 notice: what is collected, why, retention, rights, grievance contact). Registration records consent to `draft-2026-12` (`currentTermsVersion` in `features/auth/data/auth_api.dart`); publish the documents under a real version, show them from T-407's screens, and ask accounts that accepted an older version to accept the new one. **Must be done before any user outside the team signs up.** (Draft ready for owner review 2026-12-05: `docs/legal/PRIVACY_NOTICE.md`, `TERMS_OF_USE.md`, `REVIEW_CHECKLIST.md`.) | P0 | S |

### Phase 2

| ID | Feature | Item | Pri | Size |
|---|---|---|---|---|
| T-501 | F-22 | recurring_rules table, CRUD, upcoming endpoint | P0 | M |
| T-502 | F-22 | Job runner process (`python -m app.jobs`) with SKIP LOCKED claiming | P0 | M |
| T-503 | F-22 | Rule generation incl. month-end clamping and missed-run catch-up | P0 | M |
| T-504 | F-25 | EmailSender interface, console + SMTP senders, email_outbox, templates | P0 | M |
| T-505 | F-25 | Email verification and password reset (**required before public release**) | P0 | M |
| T-506 | F-26 | Notification preferences UI and enforcement, unsubscribe tokens | P0 | S |
| T-507 | F-28 | Budget threshold alerts (in-app + email) with dedupe | P0 | S |
| T-508 | F-20 | Receipt upload endpoint, FileStore, image re-encoding/EXIF strip (**done** 2026-12-08: migration `0010`, `POST/GET/DELETE /receipts`, `GET /receipts/{id}/image`, local `FileStore`, JPEG/PNG checked by content and re-encoded without metadata, the same file returns the first receipt, images deleted with the receipt, an erased transaction or the account; body size limits for every request) | P0 | M |
| T-509 | F-21 | OcrProvider interface + chosen provider + parser to Decimal (**done** 2026-12-08 on the server: Tesseract (D-09) in a background task after upload, receipt parser for merchant, date, total and tax, `reprocess`, `confirm`; line items and `suggested_category_id` later) | P0 | L |
| T-510 | F-20/21 | Flutter: camera capture (Android), file pick/drag-drop (Windows), review screen (**built** 2026-12-08: Transactions → Scan receipt; upload, waiting while the server reads, Try again (reprocess) or Enter details yourself; review in the transaction form, pre-filled, with the image and warnings, saved through `confirm`; device test by the owner still open) | P0 | M |
| T-511 | F-23/24 | PDF monthly report and transaction PDF (ReportLab or fpdf2) | P0 | M |
| T-512 | F-23 | Monthly report email (opt-in) | P1 | S |
| T-513 | F-29 | Advanced analytics (year view, merchants, averages) | P1 | M |
| T-514 | F-27 | LlmClient interface + provider adapter (interface with fake and disabled clients **built** 2026-12-09; Gemini API adapter **built** 2026-12-13, M5B step 5, D-10: `gemini-3.5-flash-lite`, `generateContent` through httpx) | P0 | M |
| T-515 | F-27 | Scoped read-only tools + isolation tests (model cannot reach other users) (**built** 2026-12-09, M5B step 2: spending summary, category breakdown, budget status, goal progress; no IDs, notes never sent, D-28) | P0 | M |
| T-516 | F-27 | Conversations, consent, quotas, retention (**built** 2026-12-09, M5B step 1: consent with its version; turning off deletes the conversations, D-27; 30 questions per user per day and a US$2 daily cap, D-29; 180-day conversation and 30-day usage purge) | P0 | M |
| T-517 | F-27 | Flutter: chat UI, consent screen (**built** 2026-12-09, M5B step 3: More → AI assistant; consent screen with what is sent, never sent and kept, its version, and a switch whose Off warns that every chat is deleted; chat list; chat with history, questions left today and error states; tested against the fake model) | P0 | M |
| T-518 | F-27 | Prompt-injection and hallucination test set (**built** 2026-12-13, M5B step 5: `tests/test_assistant_safety.py` without a model, and `tests/test_assistant_live.py`, ten questions to the real model, opt-in with `RUN_LIVE_AI=1`; 10 of 10 passed against `gemini-3.5-flash-lite` on 2026-12-13) | P1 | S |
| T-519 | F-20/21 | UPI payment screenshots (GPay, PhonePe, Paytm, BHIM): detect, extract payee, amount, time, UTR and status; mask UPI IDs and phone numbers; duplicate warning by UTR (scoped 2026-12-04, API_DOCUMENTATION.md §3.15) (**server done** 2026-12-08; tuning on real screenshots continues) | P0 | M |
| T-520 | F-20 | Flutter capture routes: Android gallery and share-to-SpendScope; Windows paste (Ctrl+V) and drag and drop; all open the pre-filled quick-add form for confirmation (**built** 2026-12-08: `image_picker`, `receive_sharing_intent`, `desktop_drop` 0.8.4, `pasteboard`; shared images wait until the user is signed in; pasted Windows bitmaps become PNG in the app; device test by the owner still open) | P0 | M |
| T-521 | F-20 | `receipt_id` on transactions (read from `receipts.transaction_id`), receipt badge and image view on the transaction (server part **done** 2026-12-08: `receipt_id` in transaction responses; the Flutter badge and image view come with T-510) | P0 | S |
| T-522 | F-27, F-47 | Chat expense logging: `propose_transaction` draft, confirmation card opening quick-add, `POST /assistant/messages/{id}/confirm`, `source = 'assistant'` (**built** 2026-12-09, M5B step 4: at most 3 drafts per question, category by name, no note; the card opens the pre-filled transaction form; migration `0012`; the fake model drafts "Spent 450 on groceries" for device checks) | P0 | M |
| T-523 | F-27 | Separate cloud OCR consent (`cloud_ocr_enabled`) and AI consent screens; both described in the privacy notice (T-409; the AI part since version 2026-12-13, M5B step 6). The cloud OCR part waits until a cloud OCR provider is added: Tesseract runs on our server (D-09) | P0 | S |
| T-524 | F-27 | Assistant polish (**built** 2026-12-13 on `feature/m5b-polish`): warmer instructions with dates as people say them (a `label` on every period and month) and at most one proactive insight from tool figures; `get_period_comparison` (a period with the one before, aggregates only); answers show bold and bullets, never links; two or three follow-up questions under the latest answer, chosen in the app. A top-merchants tool was dropped: merchants are never sent (SECURITY.md §10.4) | P1 | S |

### Future enhancements (kept from the product vision)

| ID | Feature | Pri |
|---|---|---|
| F-40 | Offline-first with local SQLite (drift) and sync | P1 |
| F-41 | Multi-currency with exchange rates | P1 |
| F-42 | Accounts/wallets and transfers | P1 |
| F-43 | Email receipt / statement import | P2 |
| F-44 | Bank statement CSV/PDF import with de-duplication | P1 |
| F-45 | AI auto-categorisation | P1 |
| F-46 | AI insights and forecasting | P2 |
| F-47 | AI actions with user confirmation | P2 |
| F-48 | Biometric app lock / Windows Hello | P1 |
| F-49 | Two-factor authentication (TOTP) | P1 |
| F-50 | Shared / household budgets | P2 |
| F-51 | iOS, macOS, web clients | P2 |
| F-52 | Push notifications (FCM, Windows toasts) | P2 |
| F-53 | Debt and loan tracking | P2 |
| F-54 | Bill splitting | P2 |
| F-55 | Tags and attachments | P2 |
| F-56 | Android home-screen widgets | P2 |
| F-57 | Salary-cycle budgeting (budget month starting on payday) | P2 |

## 4. Blockers and prerequisites

Environment status verified on 2026-12-02. Setup history and machine-specific paths are in [DEVELOPMENT_LOG.md](../DEVELOPMENT_LOG.md).

| Item | Blocks | Status |
|---|---|---|
| Flutter SDK | T-010 onward | Done: Flutter 3.50.1, Dart 3.14.0, on the user PATH |
| Android Studio | T-010 onward (Flutter Android) | Done: installed, SDK location set to the migrated SDK |
| Android SDK, command-line tools, licences, JDK | T-010 onward (Flutter Android) | Done: SDK in a path without spaces, platforms 36 and 37, NDK 28.2.13676358, licences accepted, JDK from Android Studio. Install NDK versions manually; automatic install is broken (ARCHITECTURE §14.11) |
| Visual Studio with "Desktop development with C++" | Flutter Windows builds | Done: Build Tools with the C++ workload and ATL installed by the owner 2026-12-04; Developer Mode on; first Windows build and check passed |
| PostgreSQL (local) | T-003, T-004, T-007 and all DB work | Done: PostgreSQL 18.7 at `C:\PostgreSQL\18`, localhost only; databases `spendscope` and `spendscope_test`. Windows service registration needs one elevated command (DEVELOPMENT_LOG.md) |
| Primary market confirmation (D-15) | Default currency/locale/time zone, default categories, privacy baseline | Done: India approved 2026-12-02 (INR, en-IN, Asia/Kolkata) |
| Terms of use and privacy notice (T-409) | **Any sign-up by someone outside the team** | Written (version `2026-12-13`, naming the Gemini API); the owner's lawyer review is still open (docs/legal/REVIEW_CHECKLIST.md) |
| Outstanding decisions | Various | See [DECISIONS.md](DECISIONS.md) §3 and §4 |
| AI, OCR, email and hosting providers | M4 hosting, M5–M7 | Hosting (D-12, Azure) and OCR (D-09, Tesseract on our server) decided; AI (D-10) and email (D-11) providers still deferred behind provider-independent interfaces |
