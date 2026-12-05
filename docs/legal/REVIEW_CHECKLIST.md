# Terms and Privacy Notice: review checklist (T-409)

The drafts [PRIVACY_NOTICE.md](PRIVACY_NOTICE.md) and [TERMS_OF_USE.md](TERMS_OF_USE.md) describe SpendScope as built on 2026-12-05, plus the receipt/UPI scanning and AI assistant scoped for Phase 2. They are written to be plain and accurate, but **they are not legal advice: have a lawyer familiar with the DPDP Act review them before any user outside the team signs up.**

## 1. Fill in before publishing

- [ ] Owner or company name, and postal address.
- [ ] Contact email for privacy questions (a dedicated address, not a personal one).
- [ ] Grievance Officer name and email, and the response time you commit to.
- [ ] Hosting region (D-12 is still deferred) and backup retention (T-404).
- [ ] Sub-processor list: hosting, email, and later OCR and LLM providers, with what each receives.
- [ ] City for jurisdiction (Terms §11).

## 2. Confirm with a lawyer

- [ ] **DPDP Rules, 2025:** which obligations apply to a small app at launch, and from when. This includes the required notice format, the grievance response time, breach reporting, and any minimum retention of logs. A minimum log retention may conflict with the 90-day technical records in SECURITY.md.
- [ ] Whether the notice must be offered in languages other than English (DPDP Act §5(3)), and which ones first (for example Hindi).
- [ ] The limitation of responsibility wording (Terms §9) under Indian consumer protection law.
- [ ] How to handle nominations (DPDP Act §14) in practice.

## 3. Product decisions the drafts depend on

- [ ] **Age 18+:** nothing in the app checks age today. Add an "I am 18 or older" confirmation at sign-up (cheap and recommended), or another age check, because under-18s need verifiable parental consent (DPDP Act §9).
- [ ] **Erasing deleted items:** transactions, budgets, goals and contributions that you delete are hidden (soft delete) but kept until the account is deleted. For the right to erasure, add a purge after a short period, for example 30 days. The daily job from T-402 can do it. Then fill in Privacy Notice §6.
- [ ] **Version and re-consent:** publish as `2026-12` and change `currentTermsVersion` in `features/auth/data/auth_api.dart` from `draft-2026-12`. T-407 shows the documents and asks existing accounts to accept the new version.
- [ ] **Cloud OCR and AI consent screens** (T-523) must match Privacy Notice §3 when those features ship.

## 4. Statements checked against the code (2026-12-05)

| Statement in the notice | Where it is true |
|---|---|
| Passwords stored only as Argon2id hashes | `app/core/security.py`; never in exports (`EXCLUDED_COLUMNS`) |
| IP address not stored; request contents never logged | IP only in the in-memory rate limiter (`api/v1/auth.py`); logs have no request bodies (`core/logging.py`) |
| Full data download and CSV export | `POST /users/me/export`, `GET /transactions/export.csv` (T-401, T-402) |
| Signed out everywhere on deletion; sign-in within 30 days cancels; purged after | `account_service.py`, `auth_service.login`, `jobs/purge_deleted_accounts.py`; verified on the Android emulator on 2026-12-05 |
| Each person's data separated and tested | `tests/test_isolation.py` |
| Optional features off by default | `ai_assistant_enabled` default false; `cloud_ocr_enabled` scoped (DATABASE.md) |
