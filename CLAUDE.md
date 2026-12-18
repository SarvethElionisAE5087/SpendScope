# SpendScope project guidance

## Project description

SpendScope is a privacy-first personal finance app for India, with one Flutter app for Android and Windows and a FastAPI backend. Milestones M0 to M5 are built: accounts, transactions, budgets, goals and the dashboard, exports and account deletion, receipt and UPI screenshot scanning, and the AI assistant. Email verification and password reset (M6), offline storage and the live deployment are still to come. `DEVELOPMENT_LOG.md` records the history and `docs/FEATURE_BACKLOG.md` the plan.

## Technology stack

- Frontend: Flutter and Dart, Material 3, Riverpod, go_router, Dio, flutter_secure_storage, decimal and fl_chart.
- Backend: Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic, httpx, Argon2id password hashing and JWT access tokens with rotating refresh tokens.
- Database: PostgreSQL. SQLite is reserved for future offline storage.
- Integrations: Tesseract OCR on the server, and Google Gemini behind the provider-independent `LlmClient` interface.
- Quality: pytest, ruff and strict mypy for the backend; `flutter analyze` and `flutter test` for the app; GitHub Actions runs both on every push and pull request to `main`.
- Deployment: the container image in `backend/Dockerfile` and `scripts/Deploy-Api.ps1` target Azure (see `docs/DEPLOYMENT.md`).

## Architecture guidelines

The design is a modular monolith: one Flutter client, one FastAPI backend and one PostgreSQL database. `docs/ARCHITECTURE.md` has the details.

- Keep `frontend/spendscope_app` and `backend` independently understandable.
- Backend layers: HTTP routing in `app/api`, configuration and shared concerns in `core`, persistence models in `models`, request and response contracts in `schemas`, business operations in `services`, data access in `repositories`, third-party providers in `integrations`, scheduled work in `jobs`, and small shared helpers in `utils`.
- Keep route handlers thin and business logic in services. A service may call another feature's service, never another feature's repository.
- Scope every financial query by the `user_id` from the verified token, never by a value from the request body.
- Money is never a float: `NUMERIC` in PostgreSQL, `Decimal` in Python and Dart, and strings in JSON.
- Only the backend calls third parties, each behind a small interface (`LlmClient`, `OcrProvider`, `FileStore`), so tests can use fakes.
- Flutter is feature-first (`lib/features/<feature>/data` and `presentation`). `core/` never imports `app/` or `features/`.
- Do not add architecture layers or dependencies without a concrete need.

## Coding conventions

- Follow idiomatic Dart and Python formatting and naming conventions.
- Add type annotations to Python interfaces and keep functions focused.
- Use clear, descriptive names and small, reviewable changes.
- Add or update focused tests for behaviour when implementing features. Database tests are marked `integration`, real-Tesseract tests `tesseract`, and live AI checks `live_ai`.

## Security requirements

- Never commit credentials, access tokens, signing keys, private keys, real environment files, or real receipts and screenshots. `.env.example` contains placeholders only, and test data must be invented.
- Read secrets from the environment or a secret manager.
- Validate untrusted input, and never log credentials or personal financial data.
- Keep the AI assistant's tools read-only, scoped to the user's own data and limited to totals. It stays off until the user accepts the consent screen.

## Git instructions

- Work on local branches and review git status and the diff before committing.
- Do not add a remote, commit, or push unless explicitly requested.
- Keep generated files and local configuration out of version control.

## Development rules

- Make only the changes needed for the requested task.
- Run the backend and app checks listed in `README.md` before merging.
- Keep Android and Windows setup platform-specific, and document missing SDKs or tooling rather than changing global machine configuration.
