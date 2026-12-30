# SpendScope REST API Design

| | |
|---|---|
| Status | Draft for review (planned, not implemented) |
| Version | 0.3 (review decisions applied 2026-11-30; D-15 approved 2026-12-02; see [DECISIONS.md](DECISIONS.md)) |
| Date | 2026-12-02 |
| Base URL | `https://<host>/api/v1` (development: `http://127.0.0.1:8000/api/v1`, Android emulator: `http://10.0.2.2:8000/api/v1`) |
| Implemented today | `GET /health` (outside `/api/v1`), `GET /api/v1/health/ready`, the `/auth` endpoints (register, login, refresh, logout, logout-all, change-password), `/users/me` and its profile, `/categories`, `/income-sources` and `/transactions` with its CSV export, `/budgets`, `/goals`, `/analytics` (dashboard, spending by category, trend), `/reports/monthly/{month}`, and the data export and account deletion under `/users/me`; the error format below and the `X-Request-ID` response header apply to every endpoint |

## 1. Conventions

| Topic | Convention |
|---|---|
| Format | JSON, UTF-8. `Content-Type: application/json` except uploads (`multipart/form-data`) and exports. |
| Auth | `Authorization: Bearer <access_token>` on every endpoint except register, login, refresh, password reset, verify email and health. |
| Money | Decimal **strings**: `"amount": "1250.50"`. Max 2 fractional digits on input in MVP. Never JSON numbers. |
| Dates | `YYYY-MM-DD` for calendar dates; `YYYY-MM-DDTHH:MM:SSZ` (UTC) for timestamps. Months as `YYYY-MM`. |
| IDs | UUID strings. |
| Naming | `snake_case` fields, plural resource nouns, kebab-case multi-word paths. |
| Pagination | `?limit=50&cursor=<opaque>` → response `{ "items": [...], "next_cursor": "..." \| null }`. Max limit 200. |
| Partial update | `PATCH` with only the fields to change. |
| Delete | `DELETE` returns `204`. Financial records are soft-deleted. |
| Idempotency | `Idempotency-Key: <uuid>` header accepted on `POST /transactions`, `POST /receipts`, `POST /goals/{id}/contributions`. Same key + same body returns the original response. |
| Versioning | Breaking changes go to `/api/v2`; additive fields are not breaking. |
| Rate limits | `429` with `Retry-After` (seconds). Stricter on auth and assistant endpoints. Implemented: login (5 failed attempts per minute per IP and email, then a lockout that doubles each time, up to 60 min) and register (3 attempts per minute per IP); see SECURITY.md §8. |
| Isolation | Any ID belonging to another user returns `404`. `user_id` is never accepted in a request body or query. |

### Error format (RFC 9457)

```json
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://spendscope.app/problems/validation-error",
  "title": "Validation failed",
  "status": 422,
  "code": "validation_error",
  "detail": "One or more fields are invalid.",
  "errors": [
    { "field": "amount", "message": "Must be greater than 0 with at most 2 decimal places." }
  ],
  "request_id": "01JDX7Q4F3T8M2C9N6B5V0ZK1A"
}
```

| Status | `code` examples |
|---|---|
| 400 | `bad_request` |
| 401 | `not_authenticated`, `token_expired`, `token_reused`, `invalid_credentials` (all with `WWW-Authenticate: Bearer`) |
| 403 | `email_not_verified`, `ai_not_enabled` |
| 404 | `not_found` |
| 405 | `method_not_allowed` (with an `Allow` header) |
| 409 | `conflict`, `email_taken`, `duplicate_category`, `category_in_use`, `duplicate_income_source`, `idempotency_key_reused`, `duplicate_budget` |
| 413 | `file_too_large` |
| 415 | `unsupported_media_type` |
| 422 | `validation_error`, `outdated_consent_version` |
| 429 | `rate_limited`, `ai_daily_limit_reached` (with `Retry-After`) |
| 500 | `internal_error` (generic message only; quote the `request_id` when reporting) |
| 503 | `provider_unavailable` (OCR, LLM, email), `ai_unavailable_today` (the AI spending cap is reached; with `Retry-After`), `service_unavailable` (database unreachable) |

Every response carries an `X-Request-ID` header, and problem bodies repeat it as `request_id`. A client may send its own `X-Request-ID` (8–64 letters, digits or hyphens); other values are replaced with a generated ID.

## 2. Endpoint index

Phase column: **M** = MVP, **2** = Phase 2, **F** = future.

### Health

| Method | Path | Phase | Description |
|---|---|---|---|
| GET | `/health` | done | Liveness: `{"status": "healthy", "application": "SpendScope"}`; does not touch the database |
| GET | `/api/v1/health/ready` | done | Readiness: `200 {"status": "ready", "database": "ok"}`, or `503 service_unavailable` when the database does not answer |

### Authentication

| Method | Path | Phase | Description |
|---|---|---|---|
| POST | `/auth/register` | done | Create account, returns tokens |
| POST | `/auth/login` | done | Email + password → tokens |
| POST | `/auth/refresh` | done | Rotate refresh token |
| POST | `/auth/logout` | done | Revoke current session (`204`, access token required) |
| POST | `/auth/logout-all` | done | Revoke all sessions (`204`, access token required) |
| POST | `/auth/change-password` | done | Requires current password; revokes other sessions (`204`) |
| GET | `/auth/sessions` | 2 | List active sessions/devices |
| DELETE | `/auth/sessions/{family_id}` | 2 | Revoke one device |
| POST | `/auth/verify-email/request` | 2 | Send verification email. **Required before public release** (D-21) |
| POST | `/auth/verify-email/confirm` | 2 | Confirm with token |
| POST | `/auth/password-reset/request` | 2 | Always `202`, never reveals whether email exists. **Required before public release** (D-21) |
| POST | `/auth/password-reset/confirm` | 2 | New password with token |

### Users and profile

| Method | Path | Phase | Description |
|---|---|---|---|
| GET | `/users/me` | M | Account + profile + onboarding state |
| PATCH | `/users/me` | M | Update display name |
| GET | `/users/me/profile` | M | Financial profile |
| PATCH | `/users/me/profile` | M | Update profile (partial; currency, time zone and locale cannot be cleared) |
| POST | `/users/me/onboarding/complete` | M | Mark onboarding done |
| POST | `/users/me/terms` | done | Accept the current terms and privacy notice: `{ "version": "2026-12-13", "confirmed_adult": true }` → the updated user (T-407); another version returns `422` |
| POST | `/users/me/export` | done | Download all personal data as one JSON file (synchronous in MVP) |
| DELETE | `/users/me` | done | Delete the account (password required; 30-day grace period) |

### Income sources

| Method | Path | Phase | Description |
|---|---|---|---|
| GET | `/income-sources` | done | List |
| POST | `/income-sources` | done | Create |
| PATCH | `/income-sources/{id}` | done | Update |
| DELETE | `/income-sources/{id}` | done | Soft delete |

### Categories

| Method | Path | Phase | Description |
|---|---|---|---|
| GET | `/categories?kind=expense&include_archived=false` | done | List |
| POST | `/categories` | done | Create |
| PATCH | `/categories/{id}` | done | Rename, recolour, archive, reorder |
| DELETE | `/categories/{id}` | done | Deletes if unused, otherwise `409` suggesting archive |

### Transactions

| Method | Path | Phase | Description |
|---|---|---|---|
| GET | `/transactions` | done | List with filters: `from`, `to`, `type`, `category_id`, `income_source_id`, `q`, `min_amount`, `max_amount`, `limit`, `cursor` |
| POST | `/transactions` | done | Create |
| GET | `/transactions/{id}` | done | Get |
| PATCH | `/transactions/{id}` | done | Update |
| DELETE | `/transactions/{id}` | done | Soft delete |
| GET | `/transactions/export.csv?from=&to=` | done | CSV download |
| GET | `/transactions/export.pdf?from=&to=` | 2 | PDF download |

### Budgets

| Method | Path | Phase | Description |
|---|---|---|---|
| GET | `/budgets?month=2026-11` | done | Budgets with computed status for the month |
| POST | `/budgets` | done | Create |
| GET | `/budgets/{id}` | done | Get with status |
| PATCH | `/budgets/{id}` | done | Update amount, thresholds or `repeats_monthly` for that month only |
| DELETE | `/budgets/{id}` | done | Soft delete |

### Savings goals

| Method | Path | Phase | Description |
|---|---|---|---|
| GET | `/goals` | done | List with progress |
| POST | `/goals` | done | Create |
| GET | `/goals/{id}` | done | Get with progress |
| PATCH | `/goals/{id}` | done | Update / pause / cancel |
| DELETE | `/goals/{id}` | done | Soft delete |
| GET | `/goals/{id}/contributions` | done | List contributions |
| POST | `/goals/{id}/contributions` | done | Add contribution (negative = withdrawal) |
| DELETE | `/goals/{id}/contributions/{contribution_id}` | done | Remove |

### Analytics and reports

| Method | Path | Phase | Description |
|---|---|---|---|
| GET | `/analytics/dashboard?month=2026-11` | done | Totals, by category, budgets, goals, recent transactions |
| GET | `/analytics/spending-by-category?from=&to=` | done | Category totals and percentages |
| GET | `/analytics/trend?months=6` | done | Income vs expense per month |
| GET | `/reports/monthly/2026-11` | done | Monthly summary JSON |
| POST | `/reports/monthly/2026-11/pdf` | 2 | Generate PDF (sync small, `202` + job for large) |
| GET | `/reports/exports/{id}` | 2 | Export status + short-lived download URL |
| GET | `/reports/exports/{id}/download` | 2 | Download file (auth required) |

### Recurring rules (Phase 2)

| Method | Path | Phase | Description |
|---|---|---|---|
| GET | `/recurring` | 2 | List with next occurrence |
| POST | `/recurring` | 2 | Create |
| PATCH | `/recurring/{id}` | 2 | Update, pause, resume |
| DELETE | `/recurring/{id}` | 2 | End rule (past transactions kept) |
| GET | `/recurring/upcoming?days=30` | 2 | Upcoming occurrences |

### Receipts (Phase 2)

| Method | Path | Phase | Description |
|---|---|---|---|
| POST | `/receipts` | 2 | Upload image (`multipart/form-data`, field `file`, optional `kind`) → `202`, or `200` for a file uploaded before (built, T-508) |
| GET | `/receipts` | 2 | List, newest first, `?limit=` 1–100 (built, T-508) |
| GET | `/receipts/{id}` | 2 | Status and extracted fields (built, T-508) |
| GET | `/receipts/{id}/image` | 2 | The stored image (auth required, no public URLs, `Cache-Control: no-store`; built, T-508) |
| POST | `/receipts/{id}/confirm` | 2 | Create transaction from reviewed fields → `201`; `409` once confirmed (built, T-509) |
| POST | `/receipts/{id}/reprocess` | 2 | Read the image again → `202`; `409` once confirmed (built, T-509) |
| DELETE | `/receipts/{id}` | 2 | Delete receipt and file at once; a linked transaction is kept (built, T-508) |
| PATCH | `/users/me/profile` `{ "cloud_ocr_enabled": true }` | 2 | Separate opt-in before any image goes to a cloud OCR provider; records consent time |

### AI assistant (Phase 2)

| Method | Path | Phase | Description |
|---|---|---|---|
| GET | `/assistant/consent` | 2 | `{enabled, consent_version, consented_at, current_version}`; `enabled` is false also when the user agreed to an older consent text (built, M5B step 1) |
| POST | `/assistant/consent` | 2 | `{ "enabled": true, "consent_version": "2026-12-13" }` turns it on (`422 outdated_consent_version` unless the version is current) and records version and time. `{ "enabled": false }` turns it off and **deletes all of the user's conversations at once** (D-27) (built) |
| GET | `/assistant/conversations` | 2 | List, most recent first, `?limit=` 1–100 (built) |
| POST | `/assistant/conversations` | 2 | Start a conversation → `201`; `403 ai_not_enabled` until turned on (built) |
| GET | `/assistant/conversations/{id}` | 2 | The conversation with its questions and answers, oldest first (built) |
| POST | `/assistant/conversations/{id}/messages` | 2 | Ask a question → `201` with the answer and its sources (§3.13) (built, with the read-only tools) |
| DELETE | `/assistant/conversations/{id}` | 2 | Delete the conversation and its messages at once → `204` (built) |
| POST | `/assistant/messages/{id}/confirm` | 2 | Save a transaction the assistant drafted (`id` is one of an answer's `drafts`), from the fields the user reviewed; body as `POST /transactions` → `201` with the transaction (`source: "assistant"`), `409 draft_already_confirmed` the second time (F-47; built, M5B step 4) |
| GET | `/assistant/usage` | 2 | `{questions_today, daily_limit}`, today in the user's time zone (built) |

### Notifications

| Method | Path | Phase | Description |
|---|---|---|---|
| GET | `/notifications/preferences` | M | Get preferences (stored from MVP, used in Phase 2) |
| PATCH | `/notifications/preferences` | M | Update |
| GET | `/notifications?unread=true` | 2 | In-app inbox |
| POST | `/notifications/{id}/read` | 2 | Mark read |
| POST | `/notifications/read-all` | 2 | Mark all read |
| GET | `/notifications/unsubscribe?token=` | 2 | One-click email unsubscribe (signed token, no login) |

## 3. Request and response examples

### 3.1 Register

```http
POST /api/v1/auth/register
Content-Type: application/json

{
  "email": "asha@example.com",
  "password": "example-only-N0t-a-real-password",
  "display_name": "Asha",
  "device_name": "Android – Pixel 7",
  "accepted_terms_version": "2026-12-13",
  "confirmed_adult": true
}
```

```http
HTTP/1.1 201 Created

{
  "user": {
    "id": "0193a1b2-7c4e-7d10-9b8a-5f6e2c1d3a40",
    "email": "asha@example.com",
    "display_name": "Asha",
    "email_verified": false,
    "onboarding_completed": false,
    "created_at": "2026-11-30T07:10:00Z"
  },
  "tokens": {
    "token_type": "Bearer",
    "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "expires_in": 900,
    "refresh_token": "rt_9pX3...opaque...Qz",
    "refresh_expires_in": 2592000
  }
}
```

Errors: `409 email_taken`, `422 validation_error` (weak password, invalid email).

Registration collects only email, password and display name; no income or other personal fields (D-20). The new profile is created with the India defaults `INR`, `en-IN`, `Asia/Kolkata` (D-15), or the device locale's values when the app sends them, and the user confirms or changes them in onboarding.

As implemented (T-103):

- The email is trimmed and lower-cased and must look like `name@domain.tld`.
- `display_name` is 1–100 characters with no control characters; `device_name` is optional (1–100 characters).
- The password must meet the policy in SECURITY.md §2. Violations return `422 validation_error` with `errors: [{"field": "password", ...}]`; the password is never echoed.
- Unknown fields return `422`.
- `accepted_terms_version` must be the current version of the terms and privacy notice (`2026-12`, `app/core/legal.py`); anything else returns `422`. It is stored as `users.terms_version`, together with `terms_accepted_at` set from the server clock, as the consent record (DATABASE.md §4.1).
- `confirmed_adult` must be `true`: the user confirms being 18 or older (DPDP Act 2023 §9, T-407). It is stored as `users.adult_confirmed_at`.
- Every user object includes `accepted_current_terms`. It is false until the account has accepted the current version and confirmed its age; the app then shows only the "updated terms" screen.
- The account gets its own copy of the 25 default categories (18 expense, 7 income; DATABASE.md §4.6, D-04) in the same transaction (T-107).
- Auth responses carry `Cache-Control: no-store`.

### 3.2 Login

```http
POST /api/v1/auth/login
{ "email": "asha@example.com", "password": "example-only-N0t-a-real-password", "device_name": "Windows – Desktop" }
```

`200` with the same `tokens` object (and `user`). Every login starts a new session (refresh-token family). Wrong email, wrong password and a disabled account all return the same response, with a `WWW-Authenticate: Bearer` header:

```json
{ "status": 401, "code": "invalid_credentials", "title": "Invalid email or password" }
```

### 3.3 Refresh

```http
POST /api/v1/auth/refresh
{ "refresh_token": "rt_9pX3...opaque...Qz" }
```

`200` → new `access_token` and **new** `refresh_token`; the old one is now invalid. Reusing an old refresh token returns `401 token_reused` and revokes that session family.

The response body is the `tokens` object itself, without `user`:

```json
{ "token_type": "Bearer", "access_token": "eyJ...", "expires_in": 900, "refresh_token": "rt_...", "refresh_expires_in": 2591990 }
```

Errors:

- Unknown or revoked token (for example after logout): `401 not_authenticated`.
- Expired token: `401 token_expired`.
- `refresh_expires_in` is 30 days, but never runs past 90 days from the original login (SECURITY.md §3.1).

### 3.3a Logout

`POST /auth/logout` and `POST /auth/logout-all` require `Authorization: Bearer <access_token>` and return `204 No Content`.

- `logout` revokes the refresh tokens of the session the access token belongs to (`sid` claim); `logout-all` revokes every session of the user.
- Access tokens already issued stay valid until they expire (at most 15 minutes).
- Requests without a valid access token get `401 not_authenticated`, or `401 token_expired` when the token has expired.

### 3.3b Change password

```http
POST /api/v1/auth/change-password
Authorization: Bearer eyJ...
{ "current_password": "example-only-old", "new_password": "example-only-N3w-passphrase" }
```

`204 No Content`. Implemented (T-110):

- The new password must meet the password policy (SECURITY.md §2) and differ from the current one. Otherwise: `422 validation_error` with an error on `new_password`.
- A wrong current password returns `422 wrong_password` with an error on `current_password`. It is deliberately not a `401`, which the app would treat as an expired session.
- After 5 wrong current passwords within a minute, password changes for that account return `429 rate_limited` for 60 s, doubling with each further lockout up to 60 minutes (SECURITY.md §8). This stops a stolen access token being used to guess the password.
- Every other session is revoked; the session that made the change stays signed in. Access tokens already issued to other devices stay valid until they expire (at most 15 minutes).

### 3.4 Get current user

```http
GET /api/v1/users/me
Authorization: Bearer eyJ...
```

```json
{
  "id": "0193a1b2-7c4e-7d10-9b8a-5f6e2c1d3a40",
  "email": "asha@example.com",
  "display_name": "Asha",
  "email_verified": false,
  "onboarding_completed": true,
  "created_at": "2026-12-02T10:15:00Z",
  "profile": {
    "base_currency": "INR",
    "time_zone": "Asia/Kolkata",
    "locale": "en-IN",
    "first_name": null,
    "last_name": null,
    "date_of_birth": null,
    "country_code": null,
    "occupation": "Software engineer",
    "employment_type": "salaried",
    "household_size": null,
    "dependents": null,
    "financial_goals_note": null,
    "ai_assistant_enabled": false
  }
}
```

Implemented (T-106):

- Every `/users/me` route needs an access token and acts only on the signed-in user; there is no user ID in the path. Authentication is applied to the whole router (SECURITY.md §3.5). Responses carry `Cache-Control: no-store`.
- Registration always creates the profile. If it is missing anyway, it is created with the defaults instead of failing.
- `PATCH /api/v1/users/me` with `{ "display_name": "Asha R" }` changes the display name (1–100 characters, trimmed, no control characters) and returns the body above. Email changes are not part of this endpoint.
- `POST /api/v1/users/me/onboarding/complete` marks onboarding as finished and returns the body above. Calling it again changes nothing and keeps the first completion time.

### 3.4a Personal data export and account deletion (T-402)

`POST /users/me/export` returns `200` with `Content-Disposition: attachment; filename="spendscope-export-2026-12-04.json"`: one JSON document with `format` (`spendscope-export`), `version` (1), `exported_at`, `account`, and one list per table that holds the user's data (`user_financial_profiles`, `categories`, `income_sources`, `transactions`, `budgets`, `savings_goals`, `goal_contributions`, `notification_preferences`, `refresh_tokens`). Soft-deleted rows are included with their `deleted_at`, because they are still stored until purged. Password and token hashes are never included. A test fails if a new table with a `user_id` column is missing from the export. The export is built synchronously; the asynchronous zip with receipt images (`report_exports`) comes with receipts in Phase 2.

```http
DELETE /api/v1/users/me
{ "password": "<current password>" }
```

```json
{ "purge_after": "2027-01-03T10:15:00Z", "detail": "You have been signed out everywhere. Sign in again before the purge date to cancel the deletion." }
```

`202`. Every refresh token is revoked and access tokens stop working at once. Signing in with the password before `purge_after` cancels the deletion. After that, the daily job `python -m app.jobs.purge` deletes the account, and `ON DELETE CASCADE` removes everything it owns (PRD FR-11). A wrong password returns `422` (`field: password`). Five wrong passwords in a minute pause deletion for the account (`429`), as for a password change.

### 3.5 Update profile

```http
PATCH /api/v1/users/me/profile
{ "occupation": null, "household_size": 3, "time_zone": "Asia/Kolkata" }
```

`200` with the full profile, the same shape as `GET /api/v1/users/me/profile`. Only the fields sent change; setting an optional field to `null` clears it. An empty body changes nothing.

Validation (`422 validation_failed` with field errors; nothing is saved):

- `base_currency`: 3 letters and `country_code`: 2 letters, stored in upper case (`inr` becomes `INR`). Only the format is checked; the list of supported currencies arrives with multi-currency (F-41).
- `time_zone`: an IANA name such as `Asia/Kolkata`. `locale`: a language tag such as `en-IN`. These two and `base_currency` can be changed but not cleared.
- `first_name`, `last_name`, `occupation`: 1–100 characters. `financial_goals_note`: up to 1,000 characters, line breaks allowed. Text is trimmed and control characters are rejected.
- `date_of_birth`: a date from 1900-01-01 up to today. `employment_type`: `salaried`, `self_employed`, `student`, `retired` or `other`. `household_size`: 1–50. `dependents`: 0–50.
- `ai_assistant_enabled` cannot be set here: it changes only through the AI assistant's consent flow (SECURITY.md §10). Unknown fields are rejected.

### 3.5a Categories

```http
GET /api/v1/categories?kind=expense&include_archived=false
```

```json
{
  "items": [
    { "id": "0193a1b2-8000-7aa1-8c11-2b3c4d5e6f70", "name": "Groceries", "kind": "expense", "parent_id": null,
      "icon": "shopping_cart", "color": "#4CAF50", "is_default": true, "is_archived": false, "sort_order": 1 }
  ]
}
```

```http
POST /api/v1/categories
{ "name": "Pets", "kind": "expense", "icon": "pets", "color": "#ff9800" }
```

`201` with the category. Implemented (T-201):

- `GET` lists live categories in display order (expense, then income; by `sort_order`, then name). `kind` filters; archived categories appear only with `include_archived=true`.
- `name`: 1–60 characters, trimmed, no control characters, unique per kind ignoring case (`409 duplicate_category`). `color`: `#RRGGBB`, stored in upper case. `icon`: a Material icon name such as `restaurant`. A new category goes last in its kind.
- `parent_id` (optional) makes a sub-category. The parent must be one of the user's live, unarchived, top-level categories of the same kind; otherwise `422` with an error on `parent_id`. There is one level of sub-categories (D-25), so totals never count a category twice.
- `PATCH /api/v1/categories/{id}` changes `name`, `icon`, `color`, `is_archived` or `sort_order`; `null` clears the icon or colour. The kind and parent cannot change, because transactions and budgets rely on them. Default categories (`is_default`) can be edited like any other (D-04).
- `DELETE /api/v1/categories/{id}` returns `204` and soft-deletes the category, freeing its name. A category still in use returns `409 category_in_use` with a suggestion to archive it. "In use" means it has live sub-categories, transactions or budgets. The user chooses whether to archive; nothing is archived automatically (D-24, PRD FR-05).
- Another user's category ID returns `404 not_found`, like a missing one.

### 3.5b Income sources

```http
POST /api/v1/income-sources
{ "name": "Day job", "kind": "salary", "expected_amount": "45000.00", "expected_frequency": "monthly", "pay_day": 28 }
```

`201` with the income source:

```json
{ "id": "0193a1b2-9000-7aa1-8c11-2b3c4d5e6f80", "name": "Day job", "kind": "salary", "expected_amount": "45000.00",
  "expected_frequency": "monthly", "pay_day": 28, "is_active": true }
```

Implemented (T-202):

- Only `name` (1–100 characters, unique ignoring case, `409 duplicate_income_source`) and `kind` (`salary`, `freelance`, `business`, `investment`, `rental`, `gift`, `other`) are required. Nothing about amounts is required (D-20).
- `expected_amount` is a decimal **string** with at most 2 decimals, greater than 0 and at most `999999999999.99`, in the user's base currency; JSON numbers are rejected. Responses always show 2 decimals. `expected_frequency`: `weekly`, `monthly`, `yearly` or `irregular`. `pay_day`: 1–31.
- `GET /api/v1/income-sources` lists live sources, active ones first, then by name.
- `PATCH /api/v1/income-sources/{id}` changes only the fields sent; `null` clears the amount, frequency or pay day. Setting `is_active` to false keeps a past source for history.
- `DELETE /api/v1/income-sources/{id}` returns `204` and soft-deletes the source, freeing its name.
- Another user's source ID returns `404 not_found`.

### 3.6 Create transaction

```http
POST /api/v1/transactions
Authorization: Bearer eyJ...
Idempotency-Key: 5b0f2a8e-2d1c-4f7a-9a51-0c3e6d9b7e21

{
  "type": "expense",
  "amount": "450.00",
  "occurred_on": "2026-11-29",
  "category_id": "0193a1b2-8000-7aa1-8c11-2b3c4d5e6f70",
  "merchant": "Fresh Mart",
  "note": "Weekly groceries",
  "payment_method": "upi"
}
```

```http
HTTP/1.1 201 Created
Location: /api/v1/transactions/0193a1c0-1111-7abc-8def-001122334455

{
  "id": "0193a1c0-1111-7abc-8def-001122334455",
  "type": "expense",
  "amount": "450.00",
  "currency": "INR",
  "occurred_on": "2026-11-29",
  "category": { "id": "0193a1b2-8000-7aa1-8c11-2b3c4d5e6f70", "name": "Groceries", "color": "#4CAF50", "icon": "shopping_cart" },
  "income_source": null,
  "merchant": "Fresh Mart",
  "note": "Weekly groceries",
  "payment_method": "upi",
  "source": "manual",
  "receipt_id": null,
  "recurring_rule_id": null,
  "created_at": "2026-11-30T07:15:42Z",
  "updated_at": "2026-11-30T07:15:42Z"
}
```

Validation: `amount` > 0, ≤ 2 decimals, ≤ 999,999,999,999.99; `occurred_on` not more than 1 year in the future; `category_id` must belong to the user and match the type; `income_source_id` only for income. Unknown fields are rejected (`extra = "forbid"`).

Implemented (T-204):

- `currency` comes from the profile's base currency and `source` is always `manual`; neither is accepted in the body. `receipt_id` is the receipt this transaction was confirmed from (`POST /receipts/{id}/confirm`), otherwise `null`; it is read from `receipts.transaction_id`.
- An expense needs a category of kind expense; an income may have an income category and an income source. Choosing a deleted or archived category, or a deleted income source, is rejected (`422`, error on the field); a transaction whose category was archived later can still be edited. Another user's category or source is treated as unknown.
- `Idempotency-Key` (optional, 8–64 letters, digits, `-` or `_`): a retry with the same key and the same body returns the original transaction (`201`, same body); the same key with a different body, or for a deleted transaction, returns `409 idempotency_key_reused`. Keys are per user. Simultaneous retries are settled by the unique index, so only one transaction is ever created.
- `GET /api/v1/transactions/{id}` returns one transaction; `PATCH` changes only the fields sent (`null` clears `category_id`, `income_source_id`, `merchant`, `note` or `payment_method`), and the result must still be valid as a whole; `DELETE` soft-deletes (`204`). Another user's ID returns `404`.

### 3.7 List transactions

```http
GET /api/v1/transactions?from=2026-11-01&to=2026-11-30&type=expense&limit=2
```

```json
{
  "items": [
    { "id": "0193a1c0-1111-7abc-8def-001122334455", "type": "expense", "amount": "450.00", "currency": "INR", "occurred_on": "2026-11-29", "category": { "id": "…", "name": "Groceries" }, "merchant": "Fresh Mart" },
    { "id": "0193a1bf-2222-7abc-8def-001122334466", "type": "expense", "amount": "120.00", "currency": "INR", "occurred_on": "2026-11-28", "category": { "id": "…", "name": "Transport" }, "merchant": "Metro" }
  ],
  "next_cursor": "eyJkIjoiMjAyNi0xMS0yOCIsImlkIjoiMDE5M2ExYmYtMjIyMiJ9",
  "totals": { "income": "0.00", "expense": "570.00" }
}
```

Implemented (T-204): items have the same shape as `GET /transactions/{id}`. Order: newest `occurred_on` first; within a day, the order they were added (this matches the index on `(user_id, occurred_on DESC, id)`). `from`/`to` are inclusive dates; `category_id` includes the category's sub-categories (D-25); `q` searches merchant and note, ignoring case, with `%` and `_` matched literally; `min_amount`/`max_amount` are decimal strings. `limit` is 1–200 (default 50). `next_cursor` is opaque; pass it back as `cursor` for the next page, and it is `null` on the last page. `totals` cover everything that matches the filters, not just the page. A start after the end, a minimum above the maximum or an invalid cursor returns `422`.

### 3.8 Create budget and read status

```http
POST /api/v1/budgets
{ "category_id": "0193a1b2-8000-7aa1-8c11-2b3c4d5e6f70", "month": "2026-11", "amount": "6000.00", "repeats_monthly": true, "alert_thresholds": [80, 100] }
```

Budgets are calendar-month budgets (D-18). Omit `category_id` for the overall monthly budget. A second budget for the same category and month returns `409 duplicate_budget`, enforced by a unique index so concurrent requests cannot both succeed (D-19).

```http
```

```http
GET /api/v1/budgets?month=2026-11
```

```json
{
  "month": "2026-11",
  "items": [
    {
      "id": "0193a1d0-3333-7abc-8def-001122334477",
      "category": { "id": "0193a1b2-8000-7aa1-8c11-2b3c4d5e6f70", "name": "Groceries" },
      "month": "2026-11",
      "repeats_monthly": true,
      "amount": "6000.00",
      "spent": "4870.50",
      "remaining": "1129.50",
      "percent_used": "81.18",
      "status": "warning"
    }
  ],
  "overall": { "amount": "40000.00", "spent": "28754.25", "remaining": "11245.75", "percent_used": "71.89", "status": "ok" }
}
```

`status`: `ok` (< first threshold), `warning`, `exceeded`.

Implemented (T-301):

- `category_id` must be one of the user's live, unarchived, **top-level expense** categories; its budget includes its sub-categories (D-25), so nothing is counted twice. Otherwise `422` on `category_id`. Omit it for the overall budget, which covers every expense in the month.
- `month` is `YYYY-MM` (2000-01 to 2100-12). `GET /budgets` without `month` uses this month in the profile's time zone. `alert_thresholds`: 1–5 different percentages from 1 to 100, returned sorted (default `[80, 100]`).
- `spent` is computed from the month's live expense transactions and never stored; `remaining` is negative when exceeded; `percent_used` has 2 decimals. Status: `ok` below the first threshold, `warning` from it, `exceeded` once spent is above the limit.
- Repeating budgets (`repeats_monthly`, default true) are copied into a month the first time it is read. The latest earlier row decides, deleted rows included, so a deleted or non-repeating month ends the series, and a month the user deleted is not filled in again.
- `PATCH /budgets/{id}` changes `amount`, `repeats_monthly` or `alert_thresholds` for that month only; the month and category are fixed. `DELETE` soft-deletes (`204`); the same budget can then be created again. `GET /budgets/{id}` needs no `month` (the ID is one month's row). Another user's ID returns `404`.
- A category with a live budget cannot be deleted (`409 category_in_use`, D-24).

### 3.9 Savings goal contribution

```http
POST /api/v1/goals/0193a1e0-4444-7abc-8def-001122334488/contributions
{ "amount": "2500.00", "contributed_on": "2026-11-30", "note": "November savings" }
```

```json
{
  "id": "0193a1e1-5555-7abc-8def-001122334499",
  "goal_id": "0193a1e0-4444-7abc-8def-001122334488",
  "amount": "2500.00",
  "contributed_on": "2026-11-30",
  "goal_progress": { "saved": "32500.00", "target": "100000.00", "percent": "32.50", "status": "active" }
}
```

Implemented (T-302): goals use the profile's base currency. A contribution may be negative (a withdrawal) but never zero, at most 2 decimals, dated no later than tomorrow (UTC). A withdrawal, or removing a deposit, cannot take the saved total below zero (`422`). Reaching the target sets `achieved` with `achieved_at`; dropping below it again, or raising the target, sets `active`. `PATCH` can set `status` to `active`, `paused` or `cancelled` (`achieved` is set only by the server); a cancelled goal takes no contributions. Goals list active first, then achieved, paused and cancelled. The goal row is locked while a contribution is added, so simultaneous withdrawals cannot overdraw it. Contributions are not transactions, so saving is not spending (D-17).

### 3.10 Dashboard

```http
GET /api/v1/analytics/dashboard?month=2026-11
```

```json
{
  "month": "2026-11",
  "currency": "INR",
  "income_total": "85000.00",
  "expense_total": "28754.25",
  "net": "56245.75",
  "savings_rate_percent": "66.17",
  "by_category": [
    { "category_id": "…", "name": "Housing/Rent", "amount": "15000.00", "percent": "52.17" },
    { "category_id": "…", "name": "Groceries", "amount": "4870.50", "percent": "16.94" }
  ],
  "budgets": { "on_track": 4, "warning": 1, "exceeded": 0 },
  "goals": [ { "id": "…", "name": "Emergency fund", "percent": "32.50" } ],
  "recent_transactions": [ { "id": "…", "amount": "450.00", "type": "expense", "merchant": "Fresh Mart", "occurred_on": "2026-11-29" } ]
}
```

Implemented (T-303):

- `GET /analytics/dashboard?month=` (default: this month in the profile's time zone): totals for the month; `savings_rate_percent` is net as a share of income, or `null` without income. `by_category` rolls sub-categories into their main category (D-25), largest first, with each category's share of spending; it also returns `icon` and `color`. `budgets` counts the month's budgets, the overall one included, by status. `goals` lists active and achieved goals with `saved`, `target`, `percent` and `status`. `recent_transactions` holds the 5 latest of any month, with `category_name`.
- `GET /analytics/spending-by-category?from=&to=`: inclusive dates, defaulting to the current month; returns `from`, `to`, `currency`, `total` and `items`.
- `GET /analytics/trend?months=6` (1–24): one entry per month, oldest first, ending with the current month; months without activity are zero.
- Every figure is computed on read from the user's own live data. A start after the end, or a month count outside 1–24, returns `422`.

### 3.10a Monthly summary (T-304)

`GET /reports/monthly/2026-11` returns the month in review, compared with the month before:

- **Totals:** `income_total`, `expense_total`, `net`, `savings_rate_percent` (or `null` without income), `transaction_count`.
- **Daily average:** `average_daily_expense` is spending per day, over the days so far in the current month, otherwise over the whole month.
- **Previous month:** `previous_month`, `previous_income_total`, `previous_expense_total`, and `expense_change_percent`, which is `null` when the previous month had no spending.
- **By category:** `by_category` is the dashboard's list (sub-categories rolled up, D-25) plus `previous_amount` for each category.
- **Budgets:** `budgets` has the same shape as `GET /budgets?month=`.
- **Goals:** `saved_to_goals` is the net of goal contributions dated in the month (D-17: not spending).
- **Largest expenses:** `largest_expenses` holds the top 3.

A month outside 2000-01 to 2100-12, or not in `YYYY-MM` form, returns `422`.

### 3.11 CSV export

```http
GET /api/v1/transactions/export.csv?from=2026-11-01&to=2026-11-30
Accept: text/csv
```

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="spendscope-transactions-2026-11-01_2026-11-30.csv"

date,type,amount,currency,category,income_source,merchant,note,payment_method,source
2026-11-29,expense,450.00,INR,Groceries,,Fresh Mart,Weekly groceries,upi,manual
```

Implemented (T-401):

- **Range:** `from` and `to` are inclusive and default to the current month in the profile's time zone; a start after the end returns `422`. Only the user's own live transactions are included, oldest first.
- **Columns:** `category` and `income_source` are names; `source` is how the row was created.
- **Excel:** the file is UTF-8 with a byte order mark, so Excel shows non-ASCII text correctly.
- **Formula injection (SECURITY.md §7):** user-written text (category, income source, merchant, note) that starts with `=`, `+`, `-`, `@`, a tab or a carriage return gets a leading `'`.

### 3.12 Upload receipt (Phase 2)

```http
POST /api/v1/receipts
Content-Type: multipart/form-data; boundary=----X
Idempotency-Key: 8c1d...

------X
Content-Disposition: form-data; name="file"; filename="receipt.jpg"
Content-Type: image/jpeg

<binary>
------X
Content-Disposition: form-data; name="kind"

receipt
------X--
```

```http
HTTP/1.1 202 Accepted
```

```json
{
  "id": "0193a1f0-6666-7abc-8def-0011223344aa",
  "kind": "receipt",
  "status": "pending",
  "content_type": "image/jpeg",
  "file_size_bytes": 284311,
  "extracted": null,
  "failure_reason": null,
  "transaction_id": null,
  "created_at": "2026-12-08T09:12:44Z",
  "processed_at": null,
  "duplicate": false
}
```

Built in T-508 (2026-12-08):
- **File:** JPEG or PNG only, at most 10 MB. The type is read from the file's first bytes, not its name or the part's `Content-Type`. The server decodes the image, turns it upright by its EXIF orientation, and stores a fresh copy without any metadata (no EXIF or GPS position, comments or colour profile). PNG stays PNG, so screenshots stay sharp. The longer side is capped at 3000 px.
- **`kind`:** `receipt` (default) or `upi_screenshot`.
- **Same file again:** `200` with the first receipt and `"duplicate": true`. No second receipt is created, so retrying an upload is safe without an `Idempotency-Key`.
- **Errors:** `413 file_too_large` (over 10 MB; any request body over the limits in SECURITY.md §8 gets the same answer); `422` with `field: file` and code `unsupported_file_type`, `invalid_image` (cannot be decoded) or `image_too_large` (over 40 megapixels); `422 validation_error` for a missing file or an unknown `kind`.
- **Not returned:** the owner, the storage path, the file hash and the raw OCR text.
- **Reading (T-509, 2026-12-08):** right after the `202`, the server reads the image with Tesseract (D-09) in the background: `pending` → `processing` → `processed`, or `failed` with a `failure_reason` for the user. Tesseract takes about a second. Poll `GET /receipts/{id}` until the status is `processed` or `failed`. `POST /receipts/{id}/reprocess` reads it again (`202`, back to `pending`).

```http
GET /api/v1/receipts/0193a1f0-6666-7abc-8def-0011223344aa
```

```json
{
  "id": "0193a1f0-6666-7abc-8def-0011223344aa",
  "kind": "receipt",
  "status": "processed",
  "content_type": "image/jpeg",
  "file_size_bytes": 284311,
  "extracted": {
    "merchant": "FRESH MART SUPERMARKET",
    "date": "2026-11-29",
    "total": "566.00",
    "tax": "25.72",
    "currency": "INR",
    "confidence": { "merchant": 0.6, "date": 0.85, "total": 0.9 },
    "warnings": [],
    "ocr_confidence": 0.947
  },
  "failure_reason": null,
  "transaction_id": null,
  "created_at": "2026-12-08T09:12:44Z",
  "processed_at": "2026-12-08T09:12:45Z"
}
```

A UPI payment screenshot (`kind: "upi_screenshot"`, sent as such or recognised from its text) has these fields in `extracted` instead:

```json
{
  "payee_name": "FRESH MART",
  "amount": "450.00",
  "date": "2026-12-05",
  "paid_at": "2026-12-05T19:42",
  "upi_reference": "534912345678",
  "payment_app": "gpay",
  "payment_status": "success",
  "currency": "INR",
  "confidence": { "payee_name": 0.7, "amount": 0.8, "date": 0.9 },
  "warnings": [],
  "ocr_confidence": 0.922
}
```

- **Every value is a suggestion:** it may be `null` when it could not be read. The app shows it in the quick-add form for the user to check. `confidence` is per field, from 0 to 1.
- **Receipt fields:**
  - `total` prefers "Grand Total" and "Net Amount" over a plain "Total", and never takes a sub total or a quantity.
  - `tax` is the "Total Tax", or CGST + SGST (+ IGST). It is `null` when CGST and SGST differ, because one of them was misread.
  - Line items are not read yet.
- **UPI fields:**
  - `payment_app` is `gpay`, `phonepe`, `paytm`, `bhim` or `null`.
  - `payment_status` is `success`, `failed`, `pending` or `unknown`.
  - `paid_at` is the local date and time shown on the screen.
  - `payee_name` is the "Banking name:" when the screen shows one (GPay's "Paid to" screen), otherwise the name after "To" or "Paid to", without OCR noise such as a trailing `$`.
  - A screenshot counts as UPI when it has a UPI marker (UPI, UTR, UPI Ref) with an app name or a payment word, or GPay's "Paid to" screen (a cropped screen may show no UTR): "Paid to" followed by "Banking name:", or "Paid to" on the line straight under a line that is only an amount.
  - Tesseract reads ₹ as `¥`: next to UPI wording, a `¥` before an amount is taken as a rupee sign. On a UPI screenshot, a `%` straight before digits is one too (`%95 sent to …`); a `%` after a number stays a percentage.
  - `amount` prefers an amount written with a rupee sign over a line that is only a number, because OCR can read GPay's large "₹95" as "295".
- **`warnings`:**
  - `payment_failed` or `payment_pending`: show it, and do not pre-fill it as an expense.
  - `duplicate_upi_reference`: another receipt has the same UTR. `duplicate_of` names it; the user decides.
  - `no_text_found`.
- **Privacy:** UPI IDs, email addresses and phone numbers are masked in the stored OCR text, which is never returned. That includes numbers GPay shows only in part (`+91 •••••1234`, which OCR reads as `+91 cocee *1234`); they become `+91 ****[PHONE]`. The last four digits of a bank account (`XXXXXXXX4321`, "<bank> Bank 4321", "A/c no. 4321") become `XXXX[ACCOUNT]`, and GPay's payer line ("From: <your name> (<your bank>)") becomes `From: [PAYER]`. A UPI ID is never a field.
- **Not built yet:** `suggested_category_id`.

```http
POST /api/v1/receipts/0193a1f0-6666-7abc-8def-0011223344aa/confirm
{ "type": "expense", "amount": "566.00", "occurred_on": "2026-11-29", "category_id": "0193a1b2-8000-7aa1-8c11-2b3c4d5e6f70", "merchant": "Fresh Mart", "payment_method": "upi" }
```

The body is the same as `POST /transactions` (3.6), with the values the user reviewed. The answer is `201` with the created transaction: `source: "receipt"`, `receipt_id` set, and a `Location` header. The receipt becomes `confirmed` and is linked in the same commit. Confirming works in any state except `confirmed`, so the user can also type the details while the image is still being read. Further answers:
- `409 receipt_already_confirmed` the second time, and for `reprocess` after confirming.
- `422` as for `POST /transactions` (for example an expense without a category). The receipt then stays unconfirmed.

### 3.13 Ask the AI assistant (Phase 2)

```http
POST /api/v1/assistant/conversations/0193a200-7777-7abc-8def-0011223344bb/messages
{ "content": "How much did I spend on food last month compared to October?" }
```

`201`:

```json
{
  "question": {
    "id": "0193a201-7777-7abc-8def-0011223344cb",
    "role": "user",
    "content": "How much did I spend on food last month compared to October?",
    "created_at": "2026-11-30T07:30:01Z"
  },
  "message": {
    "id": "0193a201-8888-7abc-8def-0011223344cc",
    "role": "assistant",
    "content": "In November 2026 you spent ₹6,240.00 on Food & Dining, up ₹1,110.00 (21.6%) from ₹5,130.00 in October.",
    "created_at": "2026-11-30T07:30:05Z",
    "sources": [
      { "tool": "get_category_breakdown", "arguments": { "start_date": "2026-11-01", "end_date": "2026-11-30" } },
      { "tool": "get_category_breakdown", "arguments": { "start_date": "2026-10-01", "end_date": "2026-10-31" } }
    ],
    "drafts": []
  },
  "usage": { "questions_today": 3, "daily_limit": 30 }
}
```

An answer to "Spent 450 on groceries at Fresh Mart" carries a draft instead (M5B step 4):

```json
"drafts": [
  {
    "id": "0193a201-9999-7abc-8def-0011223344cd",
    "type": "expense",
    "amount": "450.00",
    "currency": "INR",
    "occurred_on": "2026-11-30",
    "category": { "id": "0193a1b2-0000-7000-8000-000000000002", "name": "Groceries", "icon": "shopping_cart", "color": "#4CAF50" },
    "merchant": "Fresh Mart",
    "status": "proposed",
    "transaction_id": null
  }
]
```

- The question is 1 to 1000 characters. The last 20 questions and answers of the conversation go to the model with it; transaction notes never do (D-28).
- `403 ai_not_enabled`: the assistant is off, or the user agreed to an older consent text.
- `429 ai_daily_limit_reached`: the user's 30 questions for today (in their time zone) are used up; `Retry-After` says when the next day starts (D-29).
- `503 ai_unavailable_today`: the server-wide spending cap for the UTC day is reached; `Retry-After` says when it resets (D-29).
- `503 provider_unavailable`: the question is saved but not answered. It does not count towards the limit, unless the model had already used tokens looking figures up.
- `sources` and `drafts` are on each message (empty for questions), also when the conversation is opened again. `sources`: the tool calls that returned figures, with the period or month each looked at (M5B step 2; on the message since step 4).
- `drafts` (M5B step 4, F-47, T-522): transactions the model drafted with `propose_transaction`, at most 3 per question. Nothing is saved: the app shows each as a card that opens the pre-filled transaction form, and `POST /assistant/messages/{id}/confirm` saves the fields the user reviewed, with `source: "assistant"`. `category` is the category as it is now (null if none was given or it was deleted); `status` is `proposed` or `confirmed`, and once confirmed the fields are the ones saved, not the ones drafted; `transaction_id` is the saved transaction, or null if it was deleted since. Saving needs no current consent, because nothing goes to the AI provider; drafts are deleted with their conversation, so turning the assistant off deletes unsaved drafts (saved transactions stay).
- **Tools (M5B step 2, ARCHITECTURE.md §8):** `get_spending_summary`, `get_category_breakdown` and `get_period_comparison` (a period of at most 366 days, from 2000 on; the comparison adds the period just before: the previous whole months for whole months, otherwise as many days, with each total's and category's change), `get_budget_status` (one month, this month or earlier) and `get_goal_progress`. They are bound to the signed-in user and take no IDs. They return totals, category and goal names and budgets, never single transactions, merchants or notes (D-28). Every period and month carries a `label` as people say it ("November 2026", "1 Dec – 13 Dec 2026"; T-524), which the instructions tell the model to copy. `propose_transaction(type, amount, occurred_on, category, merchant)` (step 4) writes nothing: the amount is a decimal string, the date today or earlier in the user's time zone (from 2000), the category one of the user's live categories of that type by name (or "Main › Sub"), and there is no note. An unknown category comes back as an error listing the user's category names of that type, so the model can choose one or leave it out. A bad call goes back to the model as an error. Per question: at most 6 model calls and 10 tool calls. Tool calls are stored as hidden `tool` messages and are not sent again with later questions.

### 3.14 Notification preferences

```http
PATCH /api/v1/notifications/preferences
{ "budget_alerts": true, "monthly_report_email": true, "quiet_hours_start": "22:00", "quiet_hours_end": "07:00" }
```

`200` with the full preferences object.

### 3.15 Scope: receipt and UPI screenshot scanning, AI chatbot (Phase 2)

Scoped on 2026-12-04, so that the privacy notice (T-409) can describe both before they are built. Milestone M5 in FEATURE_BACKLOG.md (M5A receipts, M5B AI assistant).

**Receipt and UPI screenshot scanning (F-20, F-21; T-508 – T-510, T-519 – T-521)**

- **Capture:**
  - Android: camera, gallery, or sharing an image to SpendScope.
  - Windows: file picker, drag and drop, or pasting an image with Ctrl+V.
  - Every route sends the image to `POST /receipts`.
- **Image kinds:** `kind` is `receipt` or `upi_screenshot`, chosen by the app or detected by the backend. UPI screenshots come from GPay, PhonePe, Paytm and BHIM.
- **Extracted fields:**
  - Receipts: merchant, date, total, tax, line items.
  - UPI screenshots: payee name, amount, date and time, `upi_reference` (the UTR), `payment_app` and status. A failed or pending payment is flagged and never pre-filled as an expense.
- **Review:** the result opens the normal quick-add form, pre-filled and marked "from receipt". `POST /receipts/{id}/confirm` creates the transaction with `source: "receipt"` and links it. Transactions then show `receipt_id`, read from `receipts.transaction_id`, so the link is stored in one place only.
- **Duplicates:** the same file is caught by `sha256`. The same UPI payment from a second screenshot is caught by `upi_reference`; the app warns and the user decides.
- **Data minimisation:** UPI IDs and phone numbers in screenshots are not kept as fields. Only the payee name is stored; `ocr_raw_text` is masked before it is saved.
- **Consent:** a cloud OCR provider needs the separate `cloud_ocr_enabled` opt-in; on-server OCR does not.

**AI financial chatbot (F-27, plus F-47 drafts; T-514 – T-518, T-522, T-523)**

- **Answers:** questions about the user's own spending, budgets and goals, through the read-only tools in ARCHITECTURE.md §8.
- **Logging expenses in plain language** (built, M5B step 4): "Spent 450 on groceries at Fresh Mart today". A `propose_transaction` tool returns a draft (type, amount, date, category, merchant), stored with that tool call. The app shows it as a card under the answer that opens the pre-filled transaction form. `POST /assistant/messages/{id}/confirm` saves it with `source: "assistant"`. Nothing is written without the user's confirmation (SECURITY.md §10).
- **Consent:** off until the user opts in (`POST /assistant/consent`, DPDP Act 2023). Turning it off stops all calls to the LLM provider and deletes all of the user's conversations at once (D-27). Otherwise conversations are kept 180 days after their last message, can be deleted, are included in the data export and are deleted with the account.
- **Limits (D-29):** 30 questions per user per day, and a server-wide spending cap of US$2 per day.

## 4. Pydantic schema notes (for implementation)

- Money fields: `Annotated[Decimal, Field(gt=0, max_digits=15, decimal_places=2)]`, serialised as strings (`PlainSerializer(lambda v: f"{v:.2f}", return_type=str)`).
- All request models: `model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)`.
- Separate `Create`, `Update` (all optional) and `Read` schemas per resource; `Read` never includes `user_id`, password hashes or storage keys.
