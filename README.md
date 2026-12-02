# SpendScope

SpendScope is a cross-platform personal finance application for Android and Windows. This repository contains the Flutter app's foundation (welcome screen, theming and navigation) and a minimal FastAPI backend. It does not yet implement finance features or authentication.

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
| Flutter app (M0) | Done: welcome screen, light and dark themes, responsive layout, navigation, login and registration placeholders. Runs on the Android emulator. |
| Backend | M0 foundations done. M1 in progress: users, profiles, notification preferences and refresh tokens tables; Argon2id passwords with a common-password check; register, login, refresh and logout endpoints with JWT access tokens and rotating refresh tokens. |
| Windows desktop build | Not yet possible: requires Visual Studio with the "Desktop development with C++" workload |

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
flutter run -d emulator-5554   # use the device ID shown by `flutter devices`
```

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
