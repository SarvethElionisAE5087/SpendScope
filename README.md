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
| Backend | Scaffold only: `GET /health` with one test. Foundations (settings, database, migrations) are next (backlog T-001 – T-009). |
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

From `backend`, using the existing virtual environment:

```powershell
.venv\Scripts\python -m pytest
.venv\Scripts\python -m uvicorn app.main:app --reload   # then open http://127.0.0.1:8000/health
```

Secrets are read from environment variables. `.env.example` contains placeholders only; never commit a real `.env`.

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
