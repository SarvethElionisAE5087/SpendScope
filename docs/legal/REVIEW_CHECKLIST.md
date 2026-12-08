# Terms and Privacy Notice: review checklist (T-409)

The drafts [PRIVACY_NOTICE.md](PRIVACY_NOTICE.md) and [TERMS_OF_USE.md](TERMS_OF_USE.md) describe SpendScope as built on 2026-12-05, plus the receipt/UPI scanning and AI assistant scoped for Phase 2. They are written to be plain and accurate, but **they are not legal advice: have a lawyer familiar with the DPDP Act review them before any user outside the team signs up.**

## 1. Fill in before publishing

- [x] Owner: Mugesh M, individual developer, Chennai, Tamil Nadu, India (filled in 2026-12-05).
- [x] Grievance Officer: Mugesh M; response within 30 days.
- [ ] **Contact email:** the documents use `privacy@spendscope.app` as the owner asked. Before publishing, make sure you control that address (domain `spendscope.app`). Otherwise privacy requests could reach someone else. To change it, edit `docs/legal/PRIVACY_NOTICE.md` and `docs/legal/TERMS_OF_USE.md`, then copy both to `frontend/spendscope_app/assets/legal/` (a test checks the copies match).
- [x] Jurisdiction: Chennai, Tamil Nadu (Terms §11).
- [x] **Hosting (T-404, D-12):** Privacy Notice §4–§6 now name Microsoft Azure, the Central India region and 35-day backups. Publish them only once the deployment in docs/DEPLOYMENT.md matches. Add the email provider to §4 when email starts (M6).

## 2. Confirm with a lawyer

- [ ] **DPDP Rules, 2025:** which obligations apply to a small app at launch, and from when. This includes the required notice format, the grievance response time, breach reporting, and any minimum retention of logs. A minimum log retention may conflict with the 90-day technical records in SECURITY.md.
- [ ] Whether the notice must be offered in languages other than English (DPDP Act §5(3)), and which ones first (for example Hindi).
- [ ] The limitation of responsibility wording (Terms §9) under Indian consumer protection law.
- [ ] How to handle nominations (DPDP Act §14) in practice.

## 3. Product decisions the drafts depend on

- [x] **Age 18+:** sign-up requires "I am 18 or older" (`confirmed_adult`, stored as `users.adult_confirmed_at`); existing accounts confirm it with the new terms (built 2026-12-05).
- [x] **Erasing deleted items:** the daily job `python -m app.jobs.purge` erases deleted transactions, budgets, goals, contributions, categories and income sources 30 days after deletion (built 2026-12-05).
- [x] **Version and re-consent:** version `2026-12`; the backend accepts only the current version, and T-407 asks existing accounts to accept it.
- [ ] **Cloud OCR and AI consent screens** (T-523) must match Privacy Notice §3 when those features ship.

## 4. Statements checked against the code (2026-12-05)

| Statement in the notice | Where it is true |
|---|---|
| Passwords stored only as Argon2id hashes | `app/core/security.py`; never in exports (`EXCLUDED_COLUMNS`) |
| IP address not stored; request contents never logged | IP only in the in-memory rate limiter (`api/v1/auth.py`); logs have no request bodies (`core/logging.py`) |
| Full data download and CSV export | `POST /users/me/export`, `GET /transactions/export.csv` (T-401, T-402) |
| Signed out everywhere on deletion; sign-in within 30 days cancels; purged after | `account_service.py`, `auth_service.login`, `jobs/purge.py`; verified on the Android emulator on 2026-12-05 |
| Each person's data separated and tested | `tests/test_isolation.py` |
| Optional features off by default | `ai_assistant_enabled` default false; `cloud_ocr_enabled` scoped (DATABASE.md) |
