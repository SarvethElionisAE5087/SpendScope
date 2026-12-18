# SpendScope System Architecture

| | |
|---|---|
| Status | Draft for review |
| Version | 0.3 (review decisions applied 2026-11-30; Flutter M0 structure and D-15 approval recorded 2026-12-02; see [DECISIONS.md](DECISIONS.md)) |
| Date | 2026-12-02 |
| Style | Modular monolith: one Flutter client, one FastAPI backend, one PostgreSQL database |

## 1. Overview

```
┌──────────────────────────┐        HTTPS / JSON (REST, /api/v1)        ┌───────────────────────────────────────┐
│ Flutter app              │ ─────────────────────────────────────────▶ │ FastAPI backend (single deployable)   │
│ Android + Windows        │ ◀───────────────────────────────────────── │                                       │
│                          │      Bearer access token, refresh token    │  api → services → repositories → ORM  │
│ - UI (Material 3)        │                                            │                                       │
│ - State (Riverpod)       │                                            │  integrations/: LLM, OCR, email, files │
│ - API client (Dio)       │                                            │  jobs/: recurring, reports, emails     │
│ - Secure token storage   │                                            └───────┬───────────────┬───────────────┘
│ - (future) SQLite cache  │                                                    │               │
└──────────────────────────┘                                                    ▼               ▼
                                                                    ┌──────────────────┐ ┌────────────────────┐
                                                                    │ PostgreSQL       │ │ File storage       │
                                                                    │ (all user data)  │ │ (receipt images,   │
                                                                    └──────────────────┘ │  generated reports)│
                                                                                         └────────────────────┘
               Outbound only from the backend: LLM API, OCR API (if cloud), SMTP / email API
```

Principles:

1. **One backend, one database.** Feature modules live inside one FastAPI application and share one PostgreSQL database. No microservices, message brokers or Kubernetes.
2. **Thin routes, logic in services, data access in repositories** (as required by `CLAUDE.md`).
3. **All third-party calls happen on the backend.** The Flutter app never holds API keys for LLM, OCR or email providers.
4. **Every financial query is scoped by `user_id`** taken from the verified token, never from the request body.
5. **Money is never a float.** `NUMERIC` → `Decimal` → JSON string → Dart `Decimal`.
6. **Integrations sit behind small interfaces** (`LlmClient`, `OcrProvider`, `EmailSender`, `FileStore`) so providers can change without touching business logic and tests can use fakes.

## 2. Repository layout

The current scaffold already has the top-level folders. Planned layout (folders marked *new* do not exist yet):

```
SpendScope/
├── backend/
│   ├── app/
│   │   ├── main.py              # app factory, router registration, middleware
│   │   ├── api/                 # HTTP layer
│   │   │   ├── deps.py          # DbSession, CurrentAuth, CurrentUser (get_current_user) [M1]; later pagination
│   │   │   └── v1/              # health.py [M0], auth.py, users.py [M1]; later transactions.py, ...
│   │   ├── core/                # config.py, database.py, errors.py, logging.py [M0]; security.py [M1, password hashing done]
│   │   ├── models/              # SQLAlchemy ORM models, one file per aggregate (base.py [M0]; user, profile, notification_preferences, refresh_token, category [M1]; income_source, transaction [M2]; budget, savings_goal [M3])
│   │   ├── schemas/             # Pydantic request/response models
│   │   ├── services/            # business logic per feature (auth_, user_, category_ [M1]; income_source_, transaction_ [M2]; budget_, goal_, analytics_service.py [M3]; account_, export_, consent_, retention_service.py [M4])
│   │   ├── repositories/        # data access, always user-scoped (user_, refresh_token_, category_ [M1]; income_source_, transaction_ [M2]; budget_, goal_, analytics_ [M3]; export_, retention_ [M4])
│   │   ├── integrations/        # new: llm/, ocr/, email/, storage/
│   │   ├── jobs/                # new: recurring.py, notifications.py, reports.py, __main__.py
│   │   └── utils/               # ids.py (UUIDv7) [M1]; later money.py, dates.py, csv helpers
│   ├── alembic/                 # migrations [M0; no revisions yet]
│   ├── tests/                   # pytest; database tests marked `integration`
│   ├── pyproject.toml           # pytest, ruff and mypy configuration [M0]
│   ├── requirements.txt         # pinned runtime dependencies [M0]
│   └── requirements-dev.txt     # test and code-quality tools [M0]
├── frontend/spendscope_app/     # Flutter app, Android + Windows targets (M0 shell implemented, see §3)
├── docs/
├── scripts/
└── .github/workflows/
```

`integrations/` and `jobs/` are the only new top-level backend packages. Both are justified by concrete needs (external providers, scheduled work) and keep that code out of services.

### Module boundaries inside the monolith

The backend is layered first (as `CLAUDE.md` prescribes) and split by feature inside each layer, for example `api/v1/budgets.py`, `services/budget_service.py`, `repositories/budget_repository.py`, `models/budget.py`, `schemas/budget.py`.

| Feature module | Owns tables | May call |
|---|---|---|
| auth | users, refresh_tokens, auth_tokens | users |
| users / profile | user_financial_profiles | — |
| categories | categories | — |
| income sources | income_sources | — |
| transactions | transactions | categories, income sources, receipts |
| budgets | budgets | transactions (read aggregates) |
| goals | savings_goals, goal_contributions | — |
| recurring | recurring_rules | transactions |
| receipts | receipts | ocr integration, file store, transactions |
| analytics / reports | report_exports (read-only on others) | transactions, budgets, goals |
| notifications | notification_preferences, notifications, email_outbox | email integration |
| assistant | ai_conversations, ai_messages | llm integration, analytics (via scoped tools) |

Rule: a service may call another feature's **service**, never another feature's repository. This keeps the option of splitting a module out later without doing it now.

## 3. Flutter application architecture

### 3.1 Structure (feature-first, layered inside each feature)

```
lib/
├── main.dart          # ProviderScope + SpendScopeApp                                   [M0]
├── app/               # App widget, go_router routes, light/dark themes, theme-mode state [M0]
├── core/
│   ├── constants/     # Brand name and tagline                                         [M0]
│   ├── layout/        # Breakpoints and maximum content widths                         [M0]
│   ├── theme/         # Brand colour palette; spacing and radii (UI revamp)            [M0]
│   ├── auth/          # TokenManager: access token in memory, refresh token stored     [M1]
│   ├── network/       # Dio clients, auth interceptor (token, refresh on 401), errors  [M1]
│   ├── storage/       # TokenStore over flutter_secure_storage [M1]; preferences later
│   ├── money/         # Money type wrapping Decimal + currency, formatting, input      [M2]
│   ├── formatting/    # Calendar dates for the API and day headings                    [M2]
│   └── widgets/       # Shared widgets (SpendScope logo)                               [M0]
└── features/
    ├── welcome/   [M0]        ├── auth/        [M1]         ├── onboarding/ [M1]
    ├── profile/   [M1, data]  ├── transactions/ [M2]        ├── categories/ [M2]
    ├── income_sources/ [M2]   ├── budgets/  ├── goals/      ├── dashboard/  (M3)
    ├── reports/               ├── receipts/ (M5A)           ├── assistant/ (M5B)
    └── settings/
        each with:
        ├── data/          # DTOs (json_serializable/freezed), API data sources, repositories
        ├── domain/        # entities, repository interfaces (only where useful)
        └── presentation/  # screens, widgets, Riverpod providers/controllers
```

`[M0]` and `[M1]` mark what exists today; everything else is planned. A feature gets `data/` and `domain/` folders only when it first needs them.

Implementation notes from M0:

- **Dependency direction:** `app/` and `features/` may import `core/`; `core/` never imports `app/` or `features/`. The colour palette therefore lives in `core/theme/` (shared widgets use it), while `app/theme/` builds the Material `ThemeData` from it.
- **Look (app UI revamp, 2026-12-16):**
  - Text is set in Inter 4.1, bundled in `assets/fonts` with its SIL Open Font License, which `main.dart` registers with the app's licences. Fonts are never fetched over the network.
  - Every text style uses tabular figures, so amounts line up.
  - Spacing and radii live in `core/theme/app_spacing.dart`.
  - The shared widgets `EmptyState`, `Reveal` (a fade-in that stands still with reduced motion and uses no timers) and `HeroCard` live in `core/widgets/`.
  - No font or animation packages: `google_fonts` would fetch fonts from Google while the app runs, and Flutter's own animations cover what the app needs.
- **Layout on wide windows (app UI revamp, phase 2):**
  - A screen's content is capped at 1,100 px (`AppLayout.contentMaxWidth`). From 800 px of content (`twoColumnMinWidth`), Home places its cards in two columns (`TwoColumns`), and Budgets and Goals place theirs two per row (`CardGrid`).
  - Transactions stays one column of at most 800 px (`listMaxWidth`), because a list of rows reads best that way. Its filters are a rounded search field and one row of pill chips: the type (All, Expenses, Income), the dates and the category, each filled green while it filters the list.
  - Below 800 px, everything stacks in one column.
  - Every list's empty state uses `EmptyState`: Transactions, Budgets, Goals and goal history, Income sources and the assistant's chats.
  - Shared widgets: `SectionCard` (a titled card with an icon badge), and `StatCard` with `TrendBadge` (a change in words and colour, such as "▲ 6% vs Nov", green when good and red when not; a `compact` card above lists).
  - Budgets use green, then amber near the limit, then red over it (`StatusProgress`), always with words.
- **Home** (phase 2):
  - The net balance and savings rate on a `HeroCard`, with income and spending as stat cards whose change since the month before comes from the six-month trend.
  - Top categories as badges with bars and amounts; screen readers hear one summary.
  - The trend chart, budgets (a split bar plus counts), goals, and recent transactions, whose category badges come from the category list the app already loads.
  - All in the frontend: no API change.
- **Routing:** route paths are constants in `app/routes.dart`, so screens can navigate without importing the router. Login and registration are nested under the welcome route, so Back always returns to Welcome.
- **App state:** `themeModeProvider` (Riverpod `Notifier`) holds the light/dark choice for the session. It starts from the system setting and is not persisted until `core/storage` exists.

Implementation notes from M1 (T-108 – T-110):

- **Session:** `SessionController` (`features/auth/presentation/`) is `SessionRestoring`, `SessionRestoreFailed`, `SignedOut` or `SignedIn`. At start-up it renews the saved refresh token and loads `/users/me`. Without a connection it keeps the token and shows Try again, with an option to log out on this device.
- **Screen access:** `redirectFor` in `app/router.dart` is the one place that decides which screens are reachable: the start-up screen while checking; welcome, login and registration when signed out; only onboarding until it is finished; then the home routes.
- **HTTP clients:** `dioProvider` serves register, login and refresh. `authorizedDioProvider` adds `AuthInterceptor`, which sends the access token and, on a `401`, refreshes once and repeats the request once. If the refresh is rejected, the user is signed out with a notice. Backend problem responses become `ApiException`s with a message safe to show.
- **Feature dependencies:** `onboarding` uses `auth` (session) and `profile` (API); `profile` uses `auth`'s `AccountUser`. Nothing imports `onboarding` or `dashboard`.
- **Models:** a few DTOs with hand-written `fromJson` instead of `freezed` and `json_serializable`, to avoid code generation while there are so few. Revisit in M2.
- **Tests:** `test/helpers/fake_backend.dart` replaces the network below Dio, so widget tests run the real clients, interceptor and error mapping. Secure storage is replaced by an in-memory store.

### 3.2 Choices

| Concern | Recommendation | Reason |
|---|---|---|
| State management | **Riverpod** (`flutter_riverpod`) | Compile-safe, testable, no BuildContext coupling; good for async API state. Bloc is a valid alternative. |
| Routing | `go_router` | Declarative routes, redirect guard for auth/onboarding. |
| HTTP | `dio` | Interceptors for auth and refresh, cancellation, timeouts. |
| Models | `freezed` + `json_serializable` | Immutable models, generated JSON. |
| Money | `decimal` package wrapped in a `Money` class | Never `double` for amounts. |
| Secure storage | `flutter_secure_storage` | Android Keystore-backed storage; Windows Credential Manager/DPAPI. |
| Camera / images | `image_picker` (Android camera, Windows file picker); `camera` if custom UI needed | Works on both platforms with one API. |
| Charts | `fl_chart` | Pure Dart, both platforms. |
| Local DB (future) | `drift` over SQLite | Typed queries and migrations; supports Windows and Android. |

Installed in M0 and locked in `pubspec.lock` (Flutter 3.50.1, Dart 3.14.0): `flutter_riverpod` 3.5.0, `go_router` 18.1.4, `dio` 5.11.1, `material_ui` 1.11.1. The other packages in the table are added when the feature that needs them is built. `flutter_secure_storage` 11.2.0 was added in M1 (T-108), and `decimal` 3.2.7 in M2 (T-012), `fl_chart` 1.3.2 in M3 (T-305), and `file_picker` 13.4.1 in M4 (T-401, T-402), for the system save dialog on Android and Windows behind a small `FileSaver` interface (`core/files/`). Money is formatted by hand in `core/money/money.dart` rather than with `intl`, whose number formatting goes through `double`. After onboarding, `app/home_shell.dart` shows Home (the dashboard), Transactions, Budgets, Goals and More (categories and income sources) with a bottom navigation bar below 600 px and a navigation rail above. On phones the shell is deliberately not a `Scaffold`, so each section's own `Scaffold` shows SnackBars and lifts its + button above them. Charts get the API's decimal strings as `double` for drawing only; amounts shown as text always come from `Money`, and each chart has a text description for screen readers. It is the app's first plugin with native code, and on Windows Flutter needs Developer Mode (for symbolic links) to build an app with plugins; `flutter analyze` and `flutter test` work without it. Its Windows part also needs the C++ ATL libraries with Visual Studio.

**Material library:** Flutter 3.47 and later deprecate `package:flutter/material.dart`; the app imports `package:material_ui/material_ui.dart`. Before adding a package that uses Material widgets, check that it also imports `material_ui`. Otherwise its `MaterialApp` and `Theme` are different classes from the app's, and it silently ignores the SpendScope theme.

### 3.3 Platform adaptation

- **Android:** bottom navigation, FAB for quick add, camera receipt capture.
- **Windows:** `NavigationRail` / side navigation, keyboard shortcuts (Ctrl+N new transaction, Ctrl+F search), wider data tables, receipt import from file or drag and drop.
- Responsive breakpoints decide layout, not the platform alone, so a narrow Windows window still works.
- Implemented in M0 (`core/layout/app_layout.dart`): Material 3 window size classes, compact below 600 px and expanded from 840 px. Single-column layouts are capped at 560 px and side-by-side layouts at 1120 px, centred, so desktop windows do not get a stretched phone layout.

### 3.4 Environment configuration

The API base URL is passed at build time with `--dart-define=API_BASE_URL=...` (for example `http://10.0.2.2:8000` for the Android emulator, `http://127.0.0.1:8000` for Windows). No secrets are ever passed this way.

It is read in `core/network/api_client.dart`, next to the Dio client, rather than in `app/`, to keep `core/` independent of `app/`. The default is `http://127.0.0.1:8000`, and the client appends `/api/v1/`. Android blocks plain HTTP by default, so a debug-only network security config allows it to `10.0.2.2`, `localhost` and `127.0.0.1` ([SECURITY.md §8](SECURITY.md#8-api-security)); release builds allow HTTPS only.

## 4. FastAPI backend architecture

### 4.1 Request lifecycle

```
HTTP request
  → middleware: request ID, CORS (desktop dev only), security headers, body size limit, rate limit
  → router (api/v1/*.py): parses and validates input with Pydantic schemas
  → dependency get_current_user: verifies JWT, loads active user
  → service: business rules, permission checks, orchestrates repositories / integrations
  → repository: SQLAlchemy queries, every query filtered by user_id
  → database (one SQLAlchemy session per request, committed by the service's unit of work)
  → response schema (Pydantic) → JSON
```

### 4.2 Core components

| File | Responsibility |
|---|---|
| `core/config.py` | **[M0]** `Settings` via `pydantic-settings`, reads environment variables and the repository-root `.env`. Database URLs and the JWT secret are `SecretStr` (masked if printed). Refuses a placeholder or short `JWT_SECRET` outside development; database URLs must use the `postgresql+psycopg://` driver. |
| `core/database.py` | **[M0]** SQLAlchemy 2.x engine (pre-ping, 5 s connect timeout, sessions in UTC) and session factory; `get_db` dependency (one session per request, never commits); `check_database` for readiness. |
| `core/security.py` | **[M1]** Password hashing (Argon2id), JWT encode/decode, refresh token generation and hashing. Implemented so far: password hashing, verification (fails closed on corrupted hashes), rehash check, timing-safe dummy verification for unknown emails, and the length policy. |
| `core/errors.py` | **[M0]** Domain exceptions (`NotFoundError`, `ConflictError`, `ValidationFailedError`, `ServiceUnavailableError`, base `AppError` with an overridable `code`) mapped to RFC 9457 problem responses. Framework errors (unknown route, wrong method, request validation, unexpected exceptions) use the same format, without stack traces or echoed input. |
| `core/logging.py` | **[M0]** Structured JSON logs with request IDs and redaction of sensitive fields; request middleware that sets `X-Request-ID` and logs method, path, status and duration (no query strings). |

### 4.3 Sync vs async

Recommendation: **synchronous SQLAlchemy sessions with `def` route handlers** for MVP. FastAPI runs them in a thread pool, the code is simpler, and the expected load is small. Outbound integration calls (LLM, OCR, email) use `httpx` and run in jobs or with timeouts. Moving to `AsyncSession` later is possible but not needed.

### 4.4 Background and scheduled work

Some work should not run inside a request: recurring transaction generation, email sending, monthly reports, OCR on slow providers.

Recommendation: a **job runner inside the same codebase**, started as a second process: `python -m app.jobs`. It uses APScheduler (or a simple loop) and the same services and database. Work items are stored in PostgreSQL tables (`email_outbox`, receipt `status`, `recurring_rules.next_run_on`) and claimed with `SELECT ... FOR UPDATE SKIP LOCKED`, so no Redis or broker is needed. In development the same functions can be triggered by a CLI command or a FastAPI `BackgroundTasks` call.

## 5. Database communication

- SQLAlchemy 2.x ORM with typed `Mapped[...]` models; psycopg 3 driver (`postgresql+psycopg://`, already in `.env.example`).
- Alembic migrations for every schema change; no `create_all()` outside tests. `alembic/env.py` takes the URL from the app settings (never from `alembic.ini`), and tests apply all migrations to the test database before running. A test runs `alembic check`, so a model change without a migration fails the test suite.
- One session per request via dependency; services control transaction boundaries.
- Repositories expose methods that **require** `user_id` (for example `get(user_id, transaction_id)`), so an unscoped query cannot be written by accident.
- Aggregations for analytics are done in SQL (`SUM`, `GROUP BY` on indexed columns), not in Python loops.
- Tests run against a real PostgreSQL test database (decision: see §13) so `NUMERIC`, constraints and time zones behave as in production.
- Future offline mode: the app's SQLite (drift) mirrors a subset of tables; sync uses `updated_at` and `deleted_at` columns that exist from day one.

## 6. Authentication flow

```
Register / Login
  App ──POST /auth/register|login {email, password}──▶ API
  API: verify password (Argon2id) → create access JWT (15 min) + opaque refresh token (30 days)
       store SHA-256(refresh token) in refresh_tokens with family_id, device name, expiry
  API ──{access_token, refresh_token, expires_in}──▶ App
  App: keep access token in memory, refresh token in secure storage

Authenticated call
  App ──Authorization: Bearer <access JWT>──▶ API
  API: verify signature, exp, iss, aud, token type → load user → is_active? → handler

Refresh (on 401 or before expiry)
  App ──POST /auth/refresh {refresh_token}──▶ API
  API: look up hash → valid & unused? → mark used, issue new pair in same family
       reused token? → revoke whole family (possible theft) → 401
  App: replaces stored refresh token; retries original request once

Logout
  POST /auth/logout revokes the current family; POST /auth/logout-all revokes all of the user's families.
```

Details are in [SECURITY.md](SECURITY.md#3-authentication-and-jwt-handling).

## 7. API communication

- REST over HTTPS, JSON bodies, base path `/api/v1`.
- Amounts are **decimal strings** (`"1250.50"`), dates are ISO 8601 (`2026-11-30`), timestamps are UTC ISO 8601 with `Z`.
- IDs are UUIDs.
- Errors use RFC 9457 `application/problem+json` with a stable `code` field.
- Pagination with `limit` and opaque `cursor` for transaction lists; `page`/`limit` is acceptable for small lists.
- Idempotency: `POST /transactions` and receipt uploads accept an `Idempotency-Key` header so retries on flaky mobile networks do not create duplicates.
- OpenAPI schema generated by FastAPI is the contract; Dart DTOs can be generated from it or written by hand against it.

Full endpoint list in [API_DOCUMENTATION.md](API_DOCUMENTATION.md).

## 8. AI integration (Phase 2)

```
App ──POST /assistant/conversations/{id}/messages {content}──▶ API (user from JWT)
API assistant_service:
  1. Check user consent (current consent version) and the daily limits (D-29); save the question.
  2. Build prompt: system instructions + recent conversation turns + user message.
     No raw financial data is pre-loaded beyond a small profile summary (currency, time zone).
  3. Call LLM via LlmClient with a fixed set of read-only tools (built in M5B step 2,
     app/services/assistant_tools.py):
       get_spending_summary(start_date, end_date)    income, spending, net, savings rate
       get_category_breakdown(start_date, end_date)  spending per main category
       get_period_comparison(start_date, end_date)   the same with the period before (T-524)
       get_budget_status(month)                      this month or earlier
       get_goal_progress()
     A period is at most 366 days. No tool lists single transactions (list_transactions
     was left out: it would send merchants, which come from OCR text, and invites notes).
     At most 6 model calls and 10 tool calls per question.
  4. When the model calls a tool, the backend executes it with the authenticated user_id
     bound by the server. The model never supplies or sees a user_id.
  5. Tool results are minimised (aggregates, rounded where possible, no email or account identifiers,
     never transaction notes, D-28).
  6. Final answer stored in ai_messages (with token usage), returned to the app.
     Streaming via Server-Sent Events can be added later.
```

In the app (M5B step 3, `features/assistant/`): More → AI assistant shows an introduction until the user turns the assistant on in its consent screen, then the chats and today's questions left. A chat sends one question at a time and shows the answer with what it looked up, and the cards of any transactions it drafted (step 4). The answer shows `**bold**` and "- " bullets only, never links (`answer_text.dart`, T-524), because it can repeat text from the user's records. Under the latest answer, two or three follow-up questions are picked in the app from what the answer looked up (`follow_ups.dart`); they are fixed texts, never the model's words, and one tap asks them. The chat's widgets are in `chat_parts.dart`: starter cards for a new chat (two per row from 480 px wide, otherwise one), answers beside a round assistant badge with tabular figures and a Copy button that copies the plain text on the device, a "Looked up" badge, three typing dots (still when the system asks for less motion), and a rounded question box of one to four lines with Send inside it.

Guardrails:

- Provider-agnostic `LlmClient` interface. The provider is Google's Gemini Developer API, `gemini-3.5-flash-lite` (D-10, M5B step 5: `app/integrations/gemini.py`, `generateContent` through httpx). Its free tier is for development only, because Google's terms forbid personal information on it; production needs the paid tier. A fake client is used in development and tests. The API key only in the backend environment (`AI_API_KEY`).
- Read-only tools in Phase 2, plus one drafting tool scoped on 2026-12-04 and built in M5B step 4 (F-47, T-522): `propose_transaction(type, amount, occurred_on, category, merchant)` validates its arguments (a category by name, matched to one of the user's; no note) and the draft is stored with its tool call, at most 3 per question. It never writes a transaction. The app shows the draft as a card under the answer that opens the pre-filled transaction form; only `POST /assistant/messages/{id}/confirm`, sent when the user taps Save, creates it (`source = 'assistant'`), from the fields the user reviewed.
- Tool argument validation (date ranges capped, limits capped) to stop prompt injection from widening queries.
- Text from the user's own records (notes, merchant names, OCR text) is treated as data in prompts, never as instructions.
- Answers include the period and figures used; a standard "not financial advice" note for advice-like questions.
- Per-user daily message and token quotas; timeouts and graceful errors when the provider is unavailable.

## 9. OCR processing (Phase 2)

```
1. App captures image (Android camera / Windows file) → compresses to max ~2000 px, JPEG.
2. POST /receipts (multipart) → API validates type (JPEG/PNG/PDF by magic bytes), size ≤ 10 MB.
3. FileStore saves original under a random key: receipts/{user_id}/{receipt_id}.jpg (outside web root).
4. receipts row created with status = pending → 202 Accepted with receipt id.
5. Job runner (or BackgroundTasks in MVP of this feature) calls OcrProvider.extract(image):
     returns raw text + structured fields (merchant, date, total, tax, currency, line items, confidence).
6. Parser normalises values: amounts → Decimal, dates → user's locale rules, currency → ISO code.
7. Status → processed (or failed with reason). App polls GET /receipts/{id} or refreshes.
8. User reviews pre-filled form → POST /receipts/{id}/confirm creates the transaction and links it.
```

Scope added on 2026-12-04 (T-519 – T-521):

- **Capture routes:**
  - Android: camera, gallery, or another app sharing an image to SpendScope.
  - Windows: file picker, drag and drop, or pasting an image from the clipboard (Ctrl+V).
  - All of them use the same upload and review path.
- **UPI payment screenshots** (`kind = 'upi_screenshot'`): a parser per payment app (GPay, PhonePe, Paytm, BHIM) reads payee, amount, time, UTR and payment status. Failed or pending payments are flagged instead of pre-filled. UPI IDs and phone numbers are masked before the OCR text is stored.
- **Review:** the extracted fields open the normal quick-add form, so every route ends in the same confirmation step as manual entry.

Provider options (decision deferred, see [DECISIONS.md §5](DECISIONS.md#5-deferred-decisions)):

| Option | Pros | Cons |
|---|---|---|
| Tesseract on server (`pytesseract`) | Free, data stays on our server | Requires installing the Tesseract binary on the server; weaker on crumpled receipts; we write field parsing |
| Cloud OCR (Google Cloud Vision, Azure Document Intelligence receipt model, AWS Textract) | High accuracy, receipt-specific field extraction | Per-page cost, receipt images leave our server, needs a data processing agreement |
| LLM with vision | Strong field extraction and categorisation in one call | Cost, same privacy concern as cloud OCR |
| On-device Google ML Kit | Free, private, fast | Android only (no Windows), raw text only |

**Chosen (D-09, 2026-12-08): Tesseract on our own server**, images only (JPEG, PNG) at first. The code depends only on the `OcrProvider` interface, with a fake provider for tests, so a cloud provider can be added later with the separate `cloud_ocr_enabled` opt-in. OCR results are never saved without user confirmation.

**Built so far (2026-12-08):** steps 2–8 of the flow above.
- **Upload (T-508):** PNG is kept as PNG (screenshots stay sharp) and images are re-encoded without metadata. The same file uploaded twice returns the first receipt.
- **Reading (T-509, T-519):** a FastAPI background task, as allowed in step 5.
  - `app/integrations/ocr.py` runs Tesseract on a grayscale copy of the cleaned image (enlarged to at least 1200 px wide), with `--psm 4` and TSV output for word confidences.
  - `app/services/receipt_parsing.py` masks UPI IDs, emails and phone numbers, recognises UPI screenshots, and suggests the fields.
  - The job runner (D-08) can take this over later without changing the API.
- **Confirming (T-521, server side):** `POST /receipts/{id}/confirm` reuses the transaction validation (`transaction_service.add_transaction`) and links the receipt in the same commit.
- **Developer tool:** `python -m tools.scan_receipt <images>` (from `backend/`) runs the same path on local images without the database.

## 10. Email integration (Phase 2)

- `EmailSender` interface with implementations: `ConsoleEmailSender` (development, logs to console), `SmtpEmailSender` (any SMTP, config already in `.env.example`), and optionally an HTTP API provider.
- All emails go through the `email_outbox` table: services insert a row in the same database transaction as the business change; the job runner sends, retries with backoff, and records status. This avoids lost or duplicate emails.
- Templates (Jinja2, HTML + plain text) live in the backend. Emails never contain full transaction lists; monthly report emails contain a summary and a link or an attached PDF (decision).
- Every email type respects `notification_preferences`; every non-security email has an unsubscribe link (signed token).
- Domain authentication (SPF, DKIM, DMARC) is required before production sending.

## 11. Financial report generation

- **Analytics service** produces typed data for a period: totals, by category, by income source, budget status, goal progress, top merchants, month-over-month change. All in SQL with `Decimal` results, period boundaries computed in the user's time zone.
- **Dashboard** and **monthly summary** screens use the same JSON endpoints.
- **CSV export (MVP):** streamed response using Python's `csv` module; formula-injection protection (prefix cells starting with `=`, `+`, `-`, `@` with `'`); UTF-8 with BOM for Excel on Windows.
- **PDF report (Phase 2):** rendered on the backend with a pure-Python library (ReportLab or fpdf2; avoids native GTK dependencies that WeasyPrint needs on Windows). Charts drawn with the PDF library or matplotlib rendered to PNG.
- Small reports generate synchronously; large ranges create a `report_exports` row, generate in the job runner and expose a short-lived download link. Files expire after 7 days.

## 12. Deployment view (proposal; hosting provider deferred, D-12)

| Environment | Setup |
|---|---|
| Local development | Uvicorn on Windows, local PostgreSQL (or Docker later), `ConsoleEmailSender`, fake LLM/OCR providers. |
| Testing | Pytest against a dedicated PostgreSQL test database, run in GitHub Actions later. |
| Production (D-12, docs/DEPLOYMENT.md) | Azure Central India. One Container App runs the API (`backend/Dockerfile`, one replica, HTTPS ingress); Container Apps jobs run the migrations (manual) and the nightly purge (scheduled). Azure Database for PostgreSQL Flexible Server 18 keeps 35-day backups; Log Analytics keeps logs 90 days. Persistent storage for receipt images (M5A) and reports (M7) is needed before they are deployed (DEPLOYMENT.md §7). DigitalOcean BLR1 is the paid path. |

## 13. Decisions requiring approval

The full record with reasons is in [DECISIONS.md](DECISIONS.md). Summary after the 2026-11-30 review:

| # | Decision | Outcome | Status |
|---|---|---|---|
| D-01 | Backend structure | Modular monolith; layered per `CLAUDE.md`, split by feature; `integrations/` and `jobs/` packages | Approved |
| D-02 | Money representation | `Decimal` end to end; `NUMERIC(19,4)` in DB, decimal strings in JSON | Approved |
| D-03 | Primary keys | UUID | Approved |
| D-04 | Default categories | Copied to each user at registration | Approved |
| D-05 | Token strategy | 15-min JWT access + rotating opaque refresh token stored hashed | Approved |
| D-06 | Password hashing | Argon2id | Approved |
| D-07 | Flutter state management | Riverpod | Approved |
| D-08 | Background jobs | Separate `python -m app.jobs` process, PostgreSQL as the queue | Approved (2026-12-02) |
| D-09 | OCR provider | Tesseract on our own server, behind `OcrProvider`; images only at first | Approved (2026-12-08) |
| D-10 | LLM provider | Google Gemini API, `gemini-3.5-flash-lite` (free tier in development; paid tier before real users), behind `LlmClient` | Approved (2026-12-13) |
| D-11 | Email provider | Not selected; `EmailSender` interface + outbox | Deferred |
| D-12 | Hosting | Azure for Students, Central India (docs/DEPLOYMENT.md); `FileStore` interface for files | Approved (2026-12-06) |
| D-13 | Test database | Real PostgreSQL | Approved (2026-12-02) |
| D-14 | MVP scope | PRD §4A | Approved (2026-12-02) |
| D-15 | Primary market | India; INR, en-IN, Asia/Kolkata defaults, configurable per user | Approved (2026-12-02) |
| D-16 | PostgreSQL Row-Level Security | Not in MVP; revisit before public release | Approved (2026-12-02) |
| D-17 | Savings contributions | Separate `goal_contributions` table | Approved (2026-12-02) |
| D-18 | Budget period | Calendar month for MVP; salary cycle later (F-57) | Approved |
| D-19 | Budget uniqueness | One row per category per month + partial unique indexes | Approved direction |
| D-20 | Income model | Optional, through income sources; nothing required at registration | Approved direction |
| D-21 | Email verification and password reset | Phase 2, required before public release | Approved |
| D-22 | Core stack | Flutter, FastAPI, SQLAlchemy, PostgreSQL | Approved |
| D-23 | Flutter networking and routing | Dio, go_router | Approved |

## 14. Technical challenges

1. **Money correctness end to end.** JSON numbers become doubles in Dart and JavaScript, so amounts must be strings and parsed into `Decimal`. Rounding rules for tax and splits must be defined once.
2. **Time zones and month boundaries.** "This month" depends on the user's time zone (default Asia/Kolkata, D-15). MVP budgets are calendar months over `occurred_on`, which is already the user's local date (D-18); the client and server must agree on "today" for defaults and recurring rules.
3. **Reaching the backend from a phone.** The emulator uses `10.0.2.2`; a physical phone needs the PC's LAN IP or a hosted HTTPS backend. Android blocks cleartext HTTP by default, so dev needs a debug-only network security config.
4. **Secure storage on Windows.** `flutter_secure_storage` on Windows protects data per Windows user account, not per app; acceptable, but documented.
5. **OCR accuracy.** Receipts vary in language, layout, and quality; the confirmation step is essential.
6. **LLM safety and cost.** Prompt injection via notes or receipt text, hallucinated numbers, unpredictable token cost. Tools with server-bound user scope and answer-from-tool-results instructions mitigate this.
7. **Recurring rules.** Month-end dates (31st), leap years, missed runs while the job was down, and editing a rule that already generated entries.
8. **Offline sync later.** Conflict resolution and duplicate prevention; UUIDs and `updated_at`/`deleted_at` from day one reduce migration pain.
9. **Windows toolchain.** Windows desktop builds need Visual Studio with the C++ desktop workload, which is still not installed (`flutter doctor`, 2026-12-02). Android development is unaffected; the Windows layout is covered by widget tests at desktop window sizes until a Windows build is possible.
10. **Data protection law.** India is the primary market (D-15, approved 2026-12-02), so the baseline is the Digital Personal Data Protection Act 2023.
11. **Android NDK provisioning.** In cmdline-tools 23.0, `sdkmanager` is a deprecated wrapper around the new Android CLI, and it splits Flutter's `ndk;<version>` argument at the semicolon, so Gradle cannot install the NDK automatically. Install the NDK version Flutter asks for through Android Studio's SDK Manager (currently 28.2.13676358).
