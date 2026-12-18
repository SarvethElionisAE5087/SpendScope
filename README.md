# SpendScope

[![CI](https://github.com/SarvethElionisAE5087/SpendScope/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/SarvethElionisAE5087/SpendScope/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Flutter 3.50](https://img.shields.io/badge/Flutter-3.50-02569B?logo=flutter&logoColor=white)
![PostgreSQL 18](https://img.shields.io/badge/PostgreSQL-18-4169E1?logo=postgresql&logoColor=white)

**A privacy-first personal finance app for India: track spending, budgets and savings goals on Android and Windows, with on-server receipt scanning and a consent-based AI assistant.**

<!--
Screenshots: save PNGs in assets/screenshots/ with these names, then delete this comment line and the closing one below.

| Dashboard | Receipt scan | AI assistant |
|---|---|---|
| ![Dashboard with monthly balance and six-month trend](assets/screenshots/dashboard.png) | ![Receipt scan review screen](assets/screenshots/receipt-scan.png) | ![Assistant answering a spending question](assets/screenshots/assistant.png) |

![Scanning a receipt, checking the draft and saving it](assets/screenshots/receipt-flow.gif)

Use invented data only: no real names, UPI IDs or account numbers.
-->

## Highlights

- **One Flutter app for Android and Windows.** Material 3 in light and dark, with layouts that adapt from a 320 px phone to a wide desktop window. Inter 4.1 is bundled with the app, so no font is fetched over the network, and amounts use tabular figures in en-IN format (₹1,23,456.00).
- **Everyday money tracking.**
  - Transactions with categories and sub-categories, income sources, search and filter chips.
  - Monthly budgets that show on track, near the limit or over budget, and savings goals with contributions.
  - A dashboard with this month's net balance, the change since last month, top categories and a six-month trend.
- **Receipt and UPI screenshot scanning.**
  - Tesseract OCR runs on SpendScope's own server; there is no cloud OCR.
  - UPI IDs, phone numbers and bank account digits are masked before any text is stored.
  - Nothing is saved until you check the details.
  - Images come from the camera, gallery or share sheet on Android, or by paste or drag-and-drop on Windows.
- **An AI assistant with privacy guardrails.**
  - Google's Gemini API (`gemini-3.5-flash-lite`), off until you agree to a versioned consent screen.
  - Its tools are read-only, scoped to your own data and return totals only: transaction notes, merchants and payees are never sent.
  - Expenses it drafts are saved only after you check them.
  - 30 questions per user per day, and a US$2 daily cap for the server.
  - Prompt-injection and hallucination checks.
  - Development uses Gemini's free tier with invented data only; the server refuses the free tier in production.
- **Privacy and security by design.**
  - A Privacy Notice and Terms of Use written for India's Digital Personal Data Protection Act, 2023 (a lawyer's review is still pending), which users accept again when they change.
  - Argon2id password hashing, 15-minute access tokens with rotating refresh tokens and reuse detection, and rate limits.
  - Per-user data isolation, tested on every change.
  - A full data download, CSV export, and account deletion with 30 days to change your mind.
- **Tested automatically.**
  - 1,008 backend tests run against a real PostgreSQL database, alongside ruff and strict mypy.
  - 313 Flutter tests include accessibility checks: contrast, tap targets, and large text on a small phone.
  - GitHub Actions runs both on every push and pull request to `main` (counts from the CI run of 18 December 2026).

## Tech stack

| Layer | Technology |
|---|---|
| App | Flutter 3.50.1 (Dart 3.14), Material 3, Riverpod, go_router, Dio, fl_chart, Inter 4.1 |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic, httpx |
| Database | PostgreSQL 18; SQLite for offline storage is planned |
| OCR | Tesseract 5, on the server |
| AI | Google Gemini API, behind a provider-independent `LlmClient` interface |
| CI | GitHub Actions (Ubuntu 24.04 with a PostgreSQL 18 service), actions pinned to commit SHAs |
| Hosting | Planned: Azure for Students, Central India. The container image and deploy script are ready (`docs/DEPLOYMENT.md`); nothing is deployed yet |

## Architecture

SpendScope is a modular monolith: one Flutter client, one FastAPI backend and one PostgreSQL database.

```mermaid
flowchart LR
    subgraph Client["Flutter app · Android and Windows"]
        UI["Screens · Material 3"] --> State["Riverpod state"] --> Api["Dio API client<br/>+ secure token storage"]
    end
    subgraph Server["FastAPI backend"]
        Routes["api/v1 routes"] --> Services["services<br/>(business logic)"] --> Repos["repositories<br/>(always user-scoped)"]
        Services --> Integrations["integrations"]
    end
    Api -- "HTTPS · JSON · bearer token" --> Routes
    Repos --> DB[("PostgreSQL")]
    Integrations --> OCR["Tesseract OCR<br/>(on the server)"]
    Integrations --> Files[("File store<br/>receipt images")]
    Integrations -- "consented, totals only" --> LLM["Gemini API<br/>behind LlmClient"]
```

- **Thin routes, logic in services, data access in repositories.** A service may call another feature's service, never its repository.
- **Every financial query is scoped by the `user_id` from the verified token**, never by a value from the request body.
- **Money is never a float:** `NUMERIC` in PostgreSQL, `Decimal` in Python and Dart, and strings in JSON.
- **Only the backend calls third parties.** The app never holds an OCR or AI provider key, and each provider sits behind a small interface (`LlmClient`, `OcrProvider`, `FileStore`), so tests use fakes.

The full design is in [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Status

- **Built:**
  - M0 to M5: foundations; accounts; tracking; budgets, goals and the dashboard; exports, account deletion, legal documents and release setup; receipt and UPI scanning; and the AI assistant.
  - A UI revamp across the main screens.
- **Not yet:**
  - A public release, which waits for email verification and password reset (M6).
  - The live Azure deployment.
  - Offline storage.
- **Primary market:** India (INR, en-IN, Asia/Kolkata).

The detailed history is in [`DEVELOPMENT_LOG.md`](DEVELOPMENT_LOG.md), and the plan in [`docs/FEATURE_BACKLOG.md`](docs/FEATURE_BACKLOG.md).

## Repository structure

```
backend/                  FastAPI application (app/), migrations (alembic/), tests (tests/), tools (tools/)
frontend/spendscope_app/  Flutter app for Android and Windows
docs/                     PRD, architecture, database, API, security, deployment, backlog, decisions, legal
.github/workflows/        CI (ci.yml)
assets/, scripts/         Shared assets and helper scripts
```

## Getting started

### Backend

You need:

- Python 3.12.
- PostgreSQL 18 on `localhost:5432`, with an app role and two databases, `spendscope` and `spendscope_test`.
- Optionally, Tesseract 5 for receipt scanning (set `TESSERACT_CMD` if it is not on `PATH`).

1. Copy `.env.example` to `.env` in the repository root, and fill in `DATABASE_URL`, `TEST_DATABASE_URL` and `JWT_SECRET`. `.env.example` holds placeholders only; never commit a real `.env`. The AI assistant is off by default (`AI_PROVIDER=none`); `AI_PROVIDER=fake` gives a fixed development answer without any provider.
2. From `backend/`:

```powershell
python -m venv .venv                                   # first time only
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m alembic upgrade head            # apply database migrations
.venv\Scripts\python -m uvicorn app.main:app --reload   # http://127.0.0.1:8000/health
```

Interactive API docs are at `/docs` outside production.

### App

You need:

- Flutter 3.50.1 (Dart 3.14) and the Android SDK.
- For Windows builds, Visual Studio with the C++ desktop workload, and Windows Developer Mode (Settings → System → For developers), because Flutter links plugin code with symbolic links.

From `frontend/spendscope_app/`, with the backend running:

```powershell
flutter pub get
flutter run -d windows                                                          # Windows desktop
flutter run -d emulator-5554 --dart-define=API_BASE_URL=http://10.0.2.2:8000    # Android emulator
```

Use the device ID that `flutter devices` shows. `10.0.2.2` is this computer as seen from the Android emulator. See [`frontend/spendscope_app/README.md`](frontend/spendscope_app/README.md) for more.

### Checks

These run before every merge, locally and in CI:

```powershell
# backend/
.venv\Scripts\python -m ruff check .
.venv\Scripts\python -m ruff format --check .
.venv\Scripts\python -m mypy              # strict type checking
.venv\Scripts\python -m pytest            # unit and integration tests (integration tests use spendscope_test)

# frontend/spendscope_app/
dart format --output=none --set-exit-if-changed lib test tool
flutter analyze
flutter test
```

[GitHub Actions](.github/workflows/ci.yml) runs the same checks on every push and pull request to `main`. It uses a throwaway PostgreSQL 18 and CI-only settings, with no secrets and no `.env` file. Two groups of tests skip there:

- The 4 Tesseract tests, because the Linux runner has no Tesseract.
- The 11 live AI checks, which run only on request with `RUN_LIVE_AI=1` and a provider key.

## Documentation

- [`docs/PRD.md`](docs/PRD.md): product requirements and feature catalogue
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): system design and the Flutter and FastAPI structure
- [`docs/DATABASE.md`](docs/DATABASE.md): data model
- [`docs/API_DOCUMENTATION.md`](docs/API_DOCUMENTATION.md): REST API
- [`docs/SECURITY.md`](docs/SECURITY.md): security and privacy design
- [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md): hosting plan and checklist before external users
- [`docs/FEATURE_BACKLOG.md`](docs/FEATURE_BACKLOG.md): milestones and task backlog
- [`docs/DECISIONS.md`](docs/DECISIONS.md): decision record
- [`docs/legal/`](docs/legal/): Privacy Notice, Terms of Use and their review checklist
- [`CLAUDE.md`](CLAUDE.md): project guidance for AI-assisted development

## Licence

Copyright © 2026 Mugesh M. All rights reserved.

The source is public so that it can be read and reviewed. No licence is granted to copy, modify, distribute or deploy it. Ask the author if you would like to reuse any part of it.
