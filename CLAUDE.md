# SpendScope project guidance

## Project description

SpendScope is a cross-platform personal finance application for Android and Windows. This repository is an initial scaffold, not a complete application.

## Technology stack

- Flutter, Dart, Material Design for the frontend.
- Python, FastAPI, SQLAlchemy for the backend.
- PostgreSQL as the planned server database.
- SQLite is reserved for future local/offline storage.
- Pytest for backend tests. Docker is a future setup item.

## Architecture guidelines

- Keep frontend/spendscope_app and backend independently understandable.
- Keep HTTP routing in backend/app/api, configuration and shared concerns in core, persistence models in models, request/response contracts in schemas, business operations in services, data access in repositories, and small shared helpers in utils.
- Keep route handlers thin and move business logic into services.
- Keep database access behind repositories as the backend grows.
- Do not add architecture layers or dependencies without a concrete need.

## Coding conventions

- Follow idiomatic Dart and Python formatting and naming conventions.
- Add type annotations to Python interfaces and keep functions focused.
- Use clear, descriptive names and small, reviewable changes.
- Add or update focused tests for behavior when implementing features.

## Security requirements

- Never commit credentials, access tokens, signing keys, private keys, or real environment files.
- Read secrets from environment or a secret manager; .env.example contains placeholders only.
- Validate untrusted input and avoid logging credentials or personal financial data.
- Use secure password/token handling if authentication is added later; do not implement it in this scaffold.

## Git instructions

- Work on local branches and review git status and the diff before committing.
- Do not add a remote, commit, or push unless explicitly requested.
- Keep generated files and local configuration out of version control.

## Development rules

- Make only the changes needed for the requested task.
- Do not implement financial features or authentication as part of the initial scaffold.
- Keep Android and Windows setup platform-specific and document missing SDK/tooling rather than changing global machine configuration.