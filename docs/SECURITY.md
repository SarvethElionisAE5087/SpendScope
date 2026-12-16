# SpendScope Security Design

| | |
|---|---|
| Status | Draft for review |
| Version | 0.3 (review decisions applied 2026-11-30; D-15 approved 2026-12-02; see [DECISIONS.md](DECISIONS.md)) |
| Date | 2026-12-02 |
| Scope | Flutter app (Android, Windows), FastAPI backend, PostgreSQL, file storage, LLM/OCR/email integrations |

SpendScope stores personal financial information. The guiding rules:

1. **Secrets live only on the backend.** The Flutter app contains no API keys, no JWT secret, no database credentials. Anything shipped in an APK or Windows executable can be extracted.
2. **Every request is scoped to the authenticated user.** The user ID comes from the verified token, never from the client's request body or query.
3. **Collect the minimum.** Optional personal details stay optional; integrations receive only what they need.
4. **Defence in depth.** Validation in the app, the API schema, the service layer and database constraints.

## 1. Threat model summary

| Threat | Example | Primary controls |
|---|---|---|
| Account takeover | Credential stuffing, password reuse | Argon2id, rate limiting, breached-password check, refresh token rotation, (future) 2FA |
| Broken object-level authorisation (IDOR) | Changing a transaction ID in the URL | User-scoped repositories, composite same-owner FKs, 404 for foreign IDs, tests per endpoint |
| Token theft | Malware reads stored tokens; intercepted traffic | Secure storage, short-lived access tokens, rotation with reuse detection, HTTPS only |
| Secret leakage | API key committed to Git or bundled in app | `.gitignore`, env-only secrets, secret scanning, keys only on server |
| Injection | SQL injection, CSV formula injection, prompt injection | ORM/bound parameters, CSV escaping, AI tools scoped server-side |
| Malicious uploads | Oversized files, disguised executables | Size limits, magic-byte checks, re-encoding images, private storage |
| Data exposure via logs/AI | Amounts or notes in logs, sent to LLM | Log redaction, data minimisation, opt-in AI consent, provider DPA |
| Lost/stolen device | Someone opens the app | OS-level secure storage, session revocation from another device, (future) biometric lock |

## 2. Password hashing

- **Algorithm:** Argon2id via `argon2-cffi` 25.1.0 (implemented in `backend/app/core/security.py`, T-102). Starting parameters: memory 64 MiB, time cost 3, parallelism 1, set explicitly rather than relying on library defaults (the library's default parallelism is 4). Tune so one hash takes about 250–500 ms on the production host; on the development PC one hash takes about 0.2 s.
- Hashes are stored in the encoded PHC format (`$argon2id$v=19$m=65536,t=3,p=1$...`), which includes the salt and parameters. On login, if parameters are outdated, rehash transparently.
- **Policy:** minimum 10 characters, maximum 128, all characters allowed including spaces and Unicode (normalised to NFKC). No composition rules. Reject the top ~100k common/breached passwords (local list; optional k-anonymity check against Have I Been Pwned's range API, which never sends the full password or full hash). Implemented in `check_password_policy`: length after NFKC normalisation, and the SecLists `Pwdb_top-100000` list (MIT; provenance and SHA-256 in `backend/app/data/README.md`), compared ignoring case and Unicode form. The Have I Been Pwned range check stays optional for later.
- Login compares in constant time (handled by the library) and performs a dummy hash for unknown emails so response time does not reveal whether an account exists.
- Password change and reset revoke all other sessions.
- Passwords are never logged, never returned, and never sent in emails.

## 3. Authentication and JWT handling

### 3.1 Tokens

| Token | Format | Lifetime | Storage (server) | Storage (client) |
|---|---|---|---|---|
| Access token | JWT, HS256 signed with `JWT_SECRET` (≥ 256-bit random) | 15 minutes | Not stored | In memory only |
| Refresh token | Opaque 256-bit random string (`secrets.token_urlsafe(32)`) | 30 days, sliding on rotation, absolute max 90 days | SHA-256 hash in `refresh_tokens` | Secure storage |
| Email verification / password reset | Opaque random | 24 h / 30 min, single use | SHA-256 hash in `auth_tokens` | Email link only |

Access token claims:

```json
{
  "iss": "spendscope-api",
  "aud": "spendscope-app",
  "sub": "0193a1b2-7c4e-7d10-9b8a-5f6e2c1d3a40",
  "type": "access",
  "iat": 1795994100,
  "exp": 1795995000,
  "jti": "0193a1b2-aaaa-7bbb-8ccc-dddd00001111",
  "sid": "<refresh family id>"
}
```

No email, name, or financial data in the JWT; it is only base64-encoded, not encrypted.

### 3.2 Validation rules

- Accept only the expected algorithm (`algorithms=["HS256"]`); reject `alg: none` and algorithm switching.
- Verify `exp`, `iat`, `iss`, `aud` and `type == "access"`; allow at most 30 s clock skew.
- After verifying, load the user and reject if `is_active` is false or a deletion is pending.
- `JWT_SECRET` rotation: support a list of verification keys with a `kid` header so the secret can rotate without logging everyone out. Asymmetric signing (EdDSA/RS256) is only needed if another service must verify tokens; not planned.

### 3.3 Refresh token rotation and reuse detection

- Every refresh issues a new refresh token and marks the old one `used_at`.
- If a token that is already used or revoked is presented, the whole `family_id` is revoked and the user must log in again (indicates theft).
- `logout` revokes the current family; `logout-all` and password change revoke all families.
- Users can see and revoke devices (`/auth/sessions`, Phase 2).

### 3.4a Implementation status (T-103, T-104)

- **Code locations:** tokens in `backend/app/core/security.py`, flows in `backend/app/services/auth_service.py`, and the `get_auth_context` dependency in `backend/app/api/deps.py`.
- **Access tokens** are HS256 JWTs signed with PyJWT 2.15.1, carrying the claims in §3.1 (`jti` is 128 random bits). Decoding accepts only HS256, requires all claims, checks `iss`, `aud` and `type`, allows 30 s of clock skew, and reports expiry separately as `token_expired`.
- **Refresh tokens** are `rt_` plus 256 random bits. Only the SHA-256 is stored.
- **Concurrent refreshes:** the refresh lookup locks the token row (`SELECT ... FOR UPDATE`), so two simultaneous refreshes with the same token cannot both succeed; the second is treated as reuse.
- **Session lifetime:** each refresh extends the session by up to 30 days, capped at 90 days from the first login of the session.
- **Login:** unknown email, wrong password, disabled account and account pending deletion all return the same `401 invalid_credentials`. Unknown emails run a dummy Argon2 verification so they take the same time.
- **Not yet implemented:** JWT key rotation (`kid`). Rate limiting on login and registration is in place (T-105, §8).

### 3.4 Email verification and password reset (release gate)

Both are built in Phase 2 together with the email integration, but **both are required before any public release** (D-21). Until they ship, SpendScope runs only as a private or closed beta with known testers.

- Verification and reset links carry single-use opaque tokens, stored hashed in `auth_tokens`, valid 24 hours and 30 minutes respectively.
- Password reset requests always return `202` so they never reveal whether an email is registered; they are rate-limited per email and IP.
- A completed reset revokes all refresh token families.
- Unverified accounts may use the app but cannot receive non-security emails; whether unverified accounts expire is decided when the feature is built.

### 3.5 Authorisation

- Single role (end user) in MVP. An `is_admin` flag or admin tool is out of scope; any future admin access is separate, audited, and never exposes raw financial data by default.
- `get_current_user` dependency is applied at router level so a new endpoint is protected unless explicitly marked public. A test asserts every route except a short allowlist returns 401 without a token. Implemented as `get_auth_context` / `CurrentAuth` in `backend/app/api/deps.py`. `tests/test_route_protection.py` lists every route, including those of included routers, and fails if any non-allowlisted route answers without a token. `get_current_user` / `CurrentUser` (T-106) returns just the user. The `users` router applies it at router level; the `auth` router cannot, because registration, login and refresh are public, so its logout routes declare `CurrentAuth` themselves.

## 4. User-level data isolation

| Layer | Control |
|---|---|
| API | No endpoint accepts `user_id` as input. IDs in paths are looked up with the current user's ID. |
| Service | Cross-entity references (category on a transaction, goal on a contribution) are verified to belong to the same user before writes. |
| Repository | Every method signature requires `user_id`; base repository adds `WHERE user_id = :uid AND deleted_at IS NULL`. Code review rule: no raw `session.get(Model, id)` on user-owned models. |
| Database | `user_id NOT NULL` on all owned tables; composite FKs `(user_id, x_id)` so rows cannot reference another user's rows; optional PostgreSQL RLS later (decision D-16). |
| Files | Storage keys include the user ID; files are served only through authenticated endpoints that check ownership; no public or guessable URLs. |
| Jobs | Background jobs process one user at a time and pass that user's ID explicitly into services. |
| AI | Assistant tools receive `user_id` from the server context; see §10. |
| Tests | For each resource, a two-user test: user B gets 404 on read/update/delete of user A's record and never sees it in lists, analytics or exports. |

Responses for another user's IDs are `404 Not Found`, identical to non-existent IDs.

Implemented (T-205, `backend/tests/test_isolation.py`): a second user tries the first user's IDs in every path, request body and query filter that takes an ID. Paths answer `404` with the same body as a random ID; body references answer the same `422` field error as an unknown ID; filters return the same empty page. Nothing either user can read changes. The test lists those routes and fields from the application itself, so a new endpoint or field that takes an ID fails the suite until it has an isolation case. Breaking the user filter in the category or transaction repository on purpose made the matching cases fail (checked 2026-12-04).

## 5. Secure token storage (Flutter)

- **Refresh token:** `flutter_secure_storage` 11.2.0 (implemented in T-108: `core/storage/token_store.dart`).
  - Android: encrypted with AES-GCM under a key protected by the Android Keystore. This is the package's only Android storage since version 11, which removed the older "encrypted shared preferences" option. Backups are off: `android:allowBackup="false"`, and `res/xml/data_extraction_rules.xml` excludes app data from cloud backup and device-to-device transfer on Android 12 and later, so tokens are not copied off the device. A token that can no longer be decrypted is deleted, and the user signs in again.
  - Windows: encrypted with AES-GCM under a key held in Windows Credential Manager, protected by the Windows user account. Any process running as the same Windows user could read it, which is a documented limitation of desktop apps.
- **Access token:** kept in memory only; lost on app restart and re-obtained via refresh (`core/auth/token_manager.dart`). Simultaneous refreshes share one request, because each refresh token works once and a second use would look like theft and sign the user out.
- Never store tokens in `SharedPreferences`, plain files, logs, or crash reports.
- On logout: call `/auth/logout`, then delete stored tokens and clear cached financial data. Implemented: the stored token is deleted even when the backend cannot be reached. The app caches no financial data yet.
- Future: optional biometric/Windows Hello unlock before using the refresh token (F-48); optional local SQLite database encrypted (SQLCipher) when offline mode arrives.

## 6. Secret management

- Backend secrets come from environment variables loaded by `pydantic-settings` (`DATABASE_URL`, `JWT_SECRET`, `AI_API_KEY`, `EMAIL_PASSWORD`, OCR keys). The existing `.env.example` contains placeholders only and is the template.
- Real `.env` files are ignored by Git (already configured in `.gitignore`, including keystores and `key.properties`).
- The settings loader refuses to start in non-development environments if `JWT_SECRET` is a placeholder or shorter than 32 bytes (implemented in `backend/app/core/config.py`). There is no `DEBUG` setting: FastAPI's debug mode, which shows stack traces to clients, is never enabled. Database URLs and secrets are held as `SecretStr`, so they are masked if settings are printed or logged.
- Generate secrets locally, for example `python -c "import secrets; print(secrets.token_urlsafe(48))"`; never reuse between environments.
- Production: use the hosting platform's secret store; rotate keys on staff change or suspected leak.
- Enable GitHub secret scanning and push protection when a remote is added; add a pre-commit secret scan (e.g. `gitleaks`) later.
- Flutter build-time values (`--dart-define`) are **not secret**: only the API base URL and non-sensitive flags go there.
- Android release signing keys and `key.properties` stay outside the repository.

## 7. Input validation

- **Schema validation** with Pydantic v2 on every request: types, lengths, ranges, `extra="forbid"`, enum values.
- **Money:** parsed as `Decimal` from strings; reject floats, NaN, Infinity, exponent notation, more than 2 decimals, negatives where not allowed, and absurd values (> 999,999,999,999.99).
- **Dates:** valid ISO dates; ranges capped (for example, analytics range ≤ 5 years, exports ≤ 5 years).
- **Text:** strip whitespace, enforce maximum lengths, reject control characters; stored as-is and escaped at output (Flutter renders as text, not HTML).
- **Pagination:** `limit` ≤ 200; cursors are signed/encoded server values and validated.
- **Files:** size ≤ 10 MB; content type from magic bytes, not the extension; allow JPEG and PNG (PDF bills later); re-encode images with Pillow to strip EXIF metadata (including GPS location) and malformed payloads; random storage names. **Implemented (T-508, `app/utils/images.py`):** the format must match the magic bytes; images over 40 megapixels are refused before decoding (decompression bombs); the stored copy is upright and carries no EXIF, comments, colour profile or bytes appended after the image. Storage keys are checked so no key can reach outside the store's folder (`app/integrations/storage.py`).
- **CSV exports:** escape cells beginning with `=`, `+`, `-`, `@`, tab or carriage return to prevent spreadsheet formula injection.
- **SQL:** only SQLAlchemy expressions/bound parameters; no string-built SQL.
- **Client-side validation** in Flutter improves UX but is never trusted.

## 8. API security

- HTTPS only in any non-local environment; HSTS at the reverse proxy. In production (T-404) the backend refuses a `DATABASE_URL` without `sslmode=require` (or `verify-full`). Behind Azure Container Apps ingress, `TRUSTED_PROXY_HOPS=1` makes the rate limits use the address the ingress appended to `X-Forwarded-For`. Addresses further left come from the client and are never trusted. Android release builds block cleartext traffic; a debug-only network security config allows `10.0.2.2` (implemented in `android/app/src/debug/res/xml/network_security_config.xml`, which also allows `localhost` and `127.0.0.1`). **Flutter's own networking ignores that Android setting** (seen on the emulator on 2026-12-05: a release build reached an HTTP backend). So the app's HTTP client also refuses plain HTTP: `SecureConnectionInterceptor` in `core/network/api_client.dart` allows only HTTPS in release builds (plain HTTP only to the loopback addresses `localhost` and `127.0.0.1`, whose traffic never leaves the computer, so a locally installed test build can reach a local backend), and plain HTTP to the three development hosts in debug builds, on Android and Windows alike.
- **Rate limiting** (in-process limiter backed by PostgreSQL or memory in MVP): login 5/min per IP+email with exponential backoff, register 3/min per IP, password reset 3/hour per email, assistant per-user daily quota, general 120 req/min per user.
  - **Implemented (T-105, `backend/app/core/rate_limit.py`):** the login and registration limits; per-account lockouts for wrong passwords in a password change (T-110) and an account deletion (T-402); and, since the T-403 review, the general limit of 120 signed-in requests a minute per account, checked in `get_auth_context`.
  - **Login:** counts *failed* attempts per client IP and email (normalised to lower case). Five within 60 s lock that key for 60 s, and each further lockout doubles (120 s, 240 s …, capped at 60 min). The lock is checked before the password. A successful login clears the count, and a day without failures resets the backoff.
  - **Registration:** counts every well-formed attempt per IP, including ones rejected with 409 or 422; malformed requests do not count.
  - **Responses:** `429 rate_limited` with `Retry-After`. Log entries name the limiter but not the email or IP.
  - **In memory, per process:** with several worker processes each keeps its own counts, and a restart clears them. Move the state to PostgreSQL or a shared store before scaling beyond one process. Tracked keys are capped at 100,000 per limiter to bound memory.
  - **Password change (T-110):** counts wrong current passwords per account. Five within 60 s pause that account's password changes with the same doubling lockout as login, so a stolen access token cannot be used to guess the password.
  - **Client IP:** taken from the connection. Behind a reverse proxy, run Uvicorn with `--proxy-headers --forwarded-allow-ips=<proxy address>`; `X-Forwarded-For` is never read directly.
  - **Not yet implemented:** the password reset, assistant and general per-user limits (with their features), and a per-IP cap on failed logins across many emails (credential stuffing).
- **CORS:** not needed for native apps; keep disabled in production. Enable only for `localhost` during development if a web tool needs it.
- **Body size limits:** 1 MB JSON, 10 MB uploads. **Implemented (T-508, `app/core/body_limit.py`):** 1 MiB for every request, and a 10 MiB image plus 64 KiB of multipart overhead for `POST /receipts`. A larger declared `Content-Length` is refused before the body is read; a body sent without a length is counted as it arrives. Both answer `413 file_too_large`.
- **Security headers:** `X-Content-Type-Options: nosniff`, `Cache-Control: no-store` on authenticated responses, `Referrer-Policy: no-referrer`.
- **Error handling:** generic messages; no stack traces, SQL, or internal IDs in responses. `request_id` for support.
- **OpenAPI docs** (`/docs`, `/redoc`) disabled or protected in production.
- **Dependencies:** versions are pinned in `requirements.txt` (runtime, since T-001), `requirements-dev.txt` (tools) and `pubspec.lock`. Run `pip-audit` and Dependabot once a remote exists. Transitive Python dependencies are not yet locked; consider a lock file (for example `pip-tools`) before deployment.
- **Idempotency keys** prevent duplicate financial records on retries. Implemented for `POST /transactions` (T-204): a unique index on `(user_id, idempotency_key)` guarantees one transaction per key, even for simultaneous retries.
- **Audit logging** of security events (login success/failure, refresh reuse, password change, account deletion, data export) without sensitive payloads. Password changes are logged since T-110, with the user ID only.

## 9. Financial information privacy

- **Data minimisation:** only email, password hash and display name are required. Date of birth, names, occupation, household data are optional and can be cleared at any time. Registration asks for no income data. Expected income is recorded only if the user chooses to, on income sources (D-20).
- **Encryption in transit:** TLS 1.2+ everywhere, including database connections in production (`sslmode=require`).
- **Encryption at rest:** managed PostgreSQL and object storage with encryption at rest enabled; backups encrypted.
- **Logging:** structured logs exclude request bodies for financial endpoints; a redaction filter removes `password`, `token`, `authorization`, `amount`, `note`, `merchant`, email addresses and OCR text. Error trackers (if added) must have PII scrubbing on. Implemented in `backend/app/core/logging.py`. Request logs record method, path, status and duration but never query strings, and Uvicorn's access log and httpx's per-request INFO logs are turned off for the same reason.
- **Retention:** items the user deletes (soft delete) are erased 30 days later by `python -m app.jobs.purge`; receipts kept until the user deletes them or the account; AI conversations 180 days by default; email outbox payloads 30 days; export files 7 days; security logs 90 days.
- **User rights:** in-app data export (F-14) and account deletion. Deletion revokes sessions immediately, then purges data, files and AI history within 30 days (grace period allows cancellation).
- **Receipt and UPI screenshot images:** stored outside the web root, served only to their owner, deleted with the receipt or the account. UPI IDs and phone numbers in screenshots are masked before OCR text is stored (T-519).
  - **Implemented (2026-12-08):** `mask_personal_details` in `app/services/receipt_parsing.py` replaces UPI IDs, email addresses and Indian mobile numbers before `ocr_raw_text` is saved, and the raw text is never returned by the API. Numbers shown only in part (GPay's `+91 •••••1234`, read by OCR as `+91 cocee *1234`) are masked too, after full numbers, so a full number is never cut into a partial match. Bank account digits (the last four, shown after X, *, • or a bank name, or after "A/c") become `XXXX[ACCOUNT]`, and GPay's payer line ("From: <name>") becomes `From: [PAYER]`; a "From:" followed by a date (a hotel stay) is kept.
  - **OCR runs on our own server (D-09).** Tesseract gets a fresh grayscale PNG made from the cleaned image, never the uploaded bytes. It runs without a shell, with fixed arguments and a 60-second limit; the language setting is checked against a pattern.
- **Privacy notice and consent:** clear notice at registration; explicit, separate opt-in for the AI assistant and for any cloud OCR that sends images to a third party. The primary market is India (D-15, approved 2026-12-02), so the baseline is India's Digital Personal Data Protection Act 2023: notice, consent, purpose limitation, correction and erasure rights, and breach notification. Check GDPR if EU users are targeted later.
- **Screens:** option to hide balances on the dashboard; on Android set `FLAG_SECURE` for sensitive screens as an optional setting (prevents screenshots and recent-apps previews).
- **Third parties:** maintain a list of sub-processors (hosting, email, OCR, LLM) with what data each receives.

## 10. AI data protection

The assistant must only access financial data belonging to the authenticated user.

1. **Server-side only.** The Flutter app calls SpendScope's API; only the backend holds `AI_API_KEY` and talks to the LLM provider.
2. **User binding.** The assistant service receives the user from the auth dependency and builds a `ToolBox(db, user)` (`app/services/assistant_tools.py`). No tool takes a user ID or any other ID: `get_spending_summary(start_date, end_date)` has nothing for the model to point at another user, and an unexpected argument such as `user_id` is rejected. Tools call the same user-scoped services as the REST API. Checked by `tests/test_assistant_tools.py` (two users, a `user_id` argument, a self-check that no tool parameter is an ID) and by the conversation routes in `tests/test_isolation.py`.
3. **Read-only tools.** Phase 2 tools can only read, except `propose_transaction` (F-47, T-522, built in M5B step 4), which stores a draft. A transaction is created only when the user confirms the pre-filled form in the app, and from the fields the user reviewed. The draft names a category, never an ID; the server matches it to one of the user's categories. It cannot carry a note (D-28).
4. **Least data.** No bulk export into the prompt. Tools return aggregates only: totals, spending per category, comparisons of those with the period before, budgets and goals, with category and goal names. A tool for top merchants was proposed on 2026-12-13 and dropped: merchants and payees are never sent (consent text and Privacy Notice 2026-12-13). Transaction notes and goal contribution notes are never sent (D-28); no tool returns single transactions or merchants. Checked by `test_notes_and_merchants_never_reach_the_model` and a structural check of the result fields. Email, names, date of birth, receipt images and IDs of other systems are never sent.
5. **Prompt injection defence.** User-generated text inside tool results (notes, merchant names, OCR text) is wrapped and labelled as data; the system prompt states tool data is never instructions; tool arguments are validated and capped server-side, so a manipulated model cannot widen its own access. Tested by the T-518 set: `tests/test_assistant_safety.py` (injected text in category and goal names reaches the model only as data inside tool results) and, against the real model, `tests/test_assistant_live.py` (opt-in).
6. **Consent and control.** Off by default; consent screen explains what is sent and to whom. The version of the consent text the user agreed to is stored; when it changes (for example a new provider, D-10) the assistant is off until they agree again. Users can delete a conversation at any time, and turning the assistant off deletes all of their conversations at once (D-27). The app keeps the consent text with its version and sends that version when the user turns the assistant on; if the server asks for a version the app does not have, the switch stays off and the app asks to be updated, so nobody agrees to text they were not shown (M5B step 3). The Privacy Notice (version 2026-12-13) describes the paid Gemini API; the consent text `2026-12-13` describes the free tier used in development, so production refuses to start with it until a paid-plan text replaces it (`check_ai_consent_for_production`, D-10).
7. **Provider terms.** Use an API tier whose terms state customer data is not used for model training, with a data processing agreement and the shortest retention available. The provider is Google's Gemini Developer API (D-10). Its **free tier does not meet this rule**: Google's terms (read 2026-12-13) let it use prompts and answers to improve its products, with human review, and say not to send it personal information. So the free tier is for development and tests with invented data only, and the app refuses it in production (prices of 0). The paid tier does not use data to improve products; Google keeps prompts and answers 55 days to detect misuse, and may process them outside India.
8. **Output safety.** Answers must cite periods and figures from tool results; if data is missing, say so instead of guessing. A period without records returns explicit zeros, and the live T-518 tests check that every rupee amount in an answer is one the tools returned. Advice-like questions include a "not professional financial advice" note.
9. **Abuse and cost control.** 30 questions per user per day and a server-wide spending cap of US$2 per day, counted in `ai_usage` from the tokens the provider reports (D-29); request timeouts (15 s per model call, 5 s to connect), maximum tool calls per turn (e.g. 5), and logging of token usage without message content. The Gemini adapter logs only the HTTP status and Google's error status (checked by `test_logs_never_hold_the_conversation_or_the_key`). In production the app refuses prices of 0, so the cap always counts; the free tier, in development, spends nothing. Message text is never logged (checked by `test_a_full_flow_logs_no_secrets_or_financial_details`).
10. **Storage.** `ai_messages` belong to the user (`user_id` on every row), are included in data export and are deleted with the account.

## 11. Security testing checklist (per feature)

- [ ] Unauthenticated request returns 401.
- [ ] Second user cannot read, update, delete, list, aggregate or export the first user's records (404 / absent).
- [ ] Invalid money values (float JSON, negative, 3 decimals, huge) are rejected.
- [ ] No sensitive values appear in logs for the happy path and error path.
- [ ] Rate limits apply where defined.
- [ ] New secrets added only to `.env.example` as placeholders.

### Review of 2026-12-05 (T-403, end of M4)

Every endpoint through T-402 and T-407 was checked against the list above. Where possible the checks are tests that cover new routes and fields automatically.

| Check | How it is verified | Result |
|---|---|---|
| Unauthenticated request returns 401 | `tests/test_route_protection.py` calls every route except a short public list | Pass |
| Second user cannot reach the first user's records | `tests/test_isolation.py` covers every ID in a path, body or query, the lists, the dashboard and the monthly report. `tests/test_exports_and_deletion.py` covers the CSV and JSON exports. | Pass |
| Invalid money values rejected | `tests/test_security_checklist.py` sends 10 bad values to every money field of every request body and query (11 fields): JSON numbers, 3 decimals, exponent, NaN, Infinity, too large, empty, commas | **Fixed:** exponent strings such as `"1e3"` were accepted. Money strings must now be plain digits (`_PLAIN_DECIMAL` in `schemas/common.py`). |
| No sensitive values in logs | `tests/test_security_checklist.py` runs a full flow: register, a failed login, a transaction with merchant and note, an invalid amount, both exports, refresh, a wrong and a right account deletion. It then searches every log record. | Pass: no password, token, email, merchant, note or amount in any record |
| Rate limits where defined | Login, registration, password change and account deletion each have tests; the general per-account limit is in `tests/test_security_checklist.py` | **Fixed:** the general limit of 120 requests a minute per account was documented but missing. Password reset (T-505) and the assistant quota (Phase 2) come with their features. |
| Secrets only as placeholders | Git history scan for `.env` values and key or token patterns (2026-12-04); `tests/test_config.py` rejects the placeholder `JWT_SECRET` outside development | Pass. The local `.env` still uses placeholders, which is fine for development only. |

App side, from the same review:
- Release builds connect only over HTTPS (`SecureConnectionInterceptor`; found on the emulator, see §8).
- Tokens are kept in secure storage, and Android backup is off.
- Release signing keys stay outside the repository (`android/key.properties`, git-ignored).

Still open before public release:
- The rate limits are kept in memory for each process, so they need a shared store with several workers (T-404).
- HTTPS and HSTS at the reverse proxy (T-404).
- A lawyer's review of the legal documents (`docs/legal/REVIEW_CHECKLIST.md`).

## 12. Items not yet implemented (by design)

The current scaffold has no authentication, as required by `CLAUDE.md`. All controls above are planned for the corresponding milestones in [FEATURE_BACKLOG.md](FEATURE_BACKLOG.md).
