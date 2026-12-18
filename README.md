# SpendScope

SpendScope is a cross-platform personal finance application for Android and Windows. Accounts work end to end: registration, login, onboarding and password changes, with a FastAPI backend and PostgreSQL. Finance features (expenses, budgets, goals) start in milestone M2.

## Objectives

- Provide a clear foundation for a personal finance application.
- Keep the Flutter client and FastAPI backend as separate, maintainable components.
- Add secure, tested features incrementally.

## Technology stack

- Frontend: Flutter, Dart, Material Design 3, Riverpod, go_router, Dio
- Backend: Python, FastAPI, SQLAlchemy
- Database: PostgreSQL; SQLite is planned for future local/offline storage
- Development tools: Git, GitHub, VS Code, Android Studio, Postman, Pytest
- Docker is planned for a future setup.

## Development status

| Area | Status |
|---|---|
| Planning | Product, architecture, database, API, security and backlog documents in `docs/`; decisions recorded in `docs/DECISIONS.md` |
| Flutter app | M0 and M1 done: welcome screen, light and dark themes, responsive layout; registration, login, onboarding and change password against the backend, with the sign-in token in secure storage. M2: transaction list (by day, filters, search), add/edit/delete with undo (+ button on phones, Ctrl+N on desktops), category and income-source management, exact `Money` amounts in en-IN format. The dashboard with charts is M3. |
| Backend | M0 and M1 done: accounts, profiles, notification preferences, refresh tokens and categories tables; Argon2id passwords with a common-password check; register, login, refresh, logout and change-password endpoints with JWT access tokens and rotating refresh tokens; rate limits; `/users/me` and profile endpoints; default categories at registration. |
| Windows desktop build | Works (debug build checked 2026-12-04): needs Visual Studio Build Tools with the C++ desktop workload and ATL, and Windows Developer Mode |

Primary market: India (INR, en-IN, Asia/Kolkata defaults). See `DEVELOPMENT_LOG.md` for the detailed status and history.

## Repository structure

```
backend/                  FastAPI application (app/) and tests (tests/)
frontend/spendscope_app/  Flutter app for Android and Windows
docs/                     PRD, architecture, database, API, security, backlog, decisions
assets/, scripts/         Shared assets and helper scripts (empty placeholders)
```

## Getting started

### Flutter app

Requirements: Flutter 3.50.1 (Dart 3.14.0) and the Android SDK; for Windows builds, also Visual Studio with the C++ desktop workload. From `frontend/spendscope_app`:

```powershell
flutter pub get
flutter analyze
flutter test
flutter run -d emulator-5554 --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

Use the device ID shown by `flutter devices`. `10.0.2.2` is this computer as seen from the Android emulator, so start the backend first. Building the app needs Windows Developer Mode (Settings → System → For developers), because Flutter links plugin code with symbolic links; `flutter analyze` and `flutter test` work without it.

See `frontend/spendscope_app/README.md` for details.

### Backend

Requirements: Python 3.12 and PostgreSQL 18 running on `localhost:5432`, with an app role and two databases (`spendscope` and `spendscope_test`). Settings come from environment variables or a `.env` file in the repository root. Copy `.env.example` to `.env` and fill in `DATABASE_URL` and `TEST_DATABASE_URL`. `.env.example` contains placeholders only; never commit a real `.env`.

From `backend`:

```powershell
python -m venv .venv                                   # first time only
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m alembic upgrade head            # apply database migrations
.venv\Scripts\python -m uvicorn app.main:app --reload   # http://127.0.0.1:8000/health
```

Checks to run before every commit:

```powershell
.venv\Scripts\python -m pytest            # unit and integration tests (integration tests use spendscope_test)
.venv\Scripts\python -m ruff format --check .
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m mypy              # strict type checking
```

GitHub Actions (`.github/workflows/ci.yml`) runs the same checks, and the app's (`dart format --output=none --set-exit-if-changed lib test tool`, `flutter analyze`, `flutter test`), on every push and pull request to `main`. It uses a throwaway PostgreSQL 18 and CI-only settings: no secrets and no `.env` file.

Endpoints today: `GET /health` (liveness), `GET /api/v1/health/ready` (checks the database), the authentication endpoints `POST /api/v1/auth/register`, `/login`, `/refresh`, `/logout` and `/logout-all`, and the signed-in user's account and profile under `/api/v1/users/me` (see `docs/API_DOCUMENTATION.md`). Login and registration are rate limited in memory, per process (SECURITY.md §8). The API is not production-ready: there is no HTTPS setup or hosting yet (backlog M4). Interactive API docs are at `/docs` outside production.

## Documentation

- `docs/PRD.md`: product requirements and feature catalogue
- `docs/ARCHITECTURE.md`: system design and Flutter/FastAPI structure
- `docs/DATABASE.md`: data model
- `docs/API_DOCUMENTATION.md`: planned REST API
- `docs/SECURITY.md`: security and privacy design
- `docs/FEATURE_BACKLOG.md`: milestones and task backlog
- `docs/DECISIONS.md`: decision record
- `CLAUDE.md`: project guidance for AI-assisted development

## Planned platforms

- Android
- Windows desktop
