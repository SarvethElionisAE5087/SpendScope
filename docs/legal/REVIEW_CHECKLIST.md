# Terms and Privacy Notice: review checklist (T-409)

The drafts [PRIVACY_NOTICE.md](PRIVACY_NOTICE.md) and [TERMS_OF_USE.md](TERMS_OF_USE.md) describe SpendScope as built on 2026-12-05, plus the receipt/UPI scanning and AI assistant scoped for Phase 2. They are written to be plain and accurate, but **they are not legal advice: have a lawyer familiar with the DPDP Act review them before any user outside the team signs up.**

## 1. Fill in before publishing

- [x] Owner: Mugesh M, individual developer, Chennai, Tamil Nadu, India (filled in 2026-12-05).
- [x] Grievance Officer: Mugesh M; response within 30 days.
- [ ] **Contact email:** the documents use `privacy@spendscope.app` as the owner asked. Before publishing, make sure you control that address (domain `spendscope.app`). Otherwise privacy requests could reach someone else. To change it, edit `docs/legal/PRIVACY_NOTICE.md` and `docs/legal/TERMS_OF_USE.md`, then copy both to `frontend/spendscope_app/assets/legal/` (a test checks the copies match).
- [x] Jurisdiction: Chennai, Tamil Nadu (Terms §11).
- [x] **Hosting (T-404, D-12):** Privacy Notice §4–§6 now name Microsoft Azure, the Central India region and 35-day backups. Publish them only once the deployment in docs/DEPLOYMENT.md matches. Add the email provider to §4 when email starts (M6).
- [x] **AI provider (D-10, M5B step 6, version `2026-12-13`):** Privacy Notice §3–§6 name Google's Gemini API, what it receives and never receives, Google's 55-day copies, and processing outside India; Terms §6 points to them. They describe the **paid** Gemini API. Publish them only with the paid tier and an AI consent text that matches §3 (DEPLOYMENT.md §7).

## 2. Confirm with a lawyer

- [ ] **DPDP Rules, 2025:** which obligations apply to a small app at launch, and from when. This includes the required notice format, the grievance response time, breach reporting, and any minimum retention of logs. A minimum log retention may conflict with the 90-day technical records in SECURITY.md.
- [ ] Whether the notice must be offered in languages other than English (DPDP Act §5(3)), and which ones first (for example Hindi).
- [ ] The limitation of responsibility wording (Terms §9) under Indian consumer protection law.
- [ ] How to handle nominations (DPDP Act §14) in practice.
- [ ] Sending AI assistant data to Google, which may process it outside India: is the wording of Privacy Notice §5 enough, given that the DPDP Act (§16) lets the government restrict transfers to named countries? Are Google's terms for the paid Gemini API enough as the processor contract?
- [ ] Google's Gemini API terms say the API is "for developers building with Google AI models for professional or business purposes, not for consumer use", and "Don't rely on the Services for … financial … advice". Confirm that offering SpendScope's assistant to consumers on the paid API fits them.

## 3. Product decisions the drafts depend on

- [x] **Age 18+:** sign-up requires "I am 18 or older" (`confirmed_adult`, stored as `users.adult_confirmed_at`); existing accounts confirm it with the new terms (built 2026-12-05).
- [x] **Erasing deleted items:** the daily job `python -m app.jobs.purge` erases deleted transactions, budgets, goals, contributions, categories and income sources 30 days after deletion (built 2026-12-05).
- [x] **Version and re-consent:** version `2026-12-13` (was `2026-12`; the new version names the Gemini API); the backend accepts only the current version, and T-407 asks existing accounts to accept it. Both documents state the version, which tests check on both sides.
- [ ] **Cloud OCR and AI consent screens** (T-523) must match Privacy Notice §3 when those features ship. The AI consent text `2026-12-13` describes the free tier used in development, so it does not match §3 yet; production refuses to start with it (DEPLOYMENT.md §7).

## 4. Statements checked against the code (2026-12-05; AI rows 2026-12-13)

| Statement in the notice | Where it is true |
|---|---|
| Passwords stored only as Argon2id hashes | `app/core/security.py`; never in exports (`EXCLUDED_COLUMNS`) |
| IP address not stored; request contents never logged | IP only in the in-memory rate limiter (`api/v1/auth.py`); logs have no request bodies (`core/logging.py`) |
| Full data download and CSV export | `POST /users/me/export`, `GET /transactions/export.csv` (T-401, T-402) |
| Signed out everywhere on deletion; sign-in within 30 days cancels; purged after | `account_service.py`, `auth_service.login`, `jobs/purge.py`; verified on the Android emulator on 2026-12-05 |
| Each person's data separated and tested | `tests/test_isolation.py` |
| Optional features off by default | `ai_assistant_enabled` default false; `cloud_ocr_enabled` scoped (DATABASE.md) |
| Notes, single transactions and merchants never sent to the AI provider | `app/services/assistant_tools.py`; `test_notes_and_merchants_never_reach_the_model` |
| Real users' data never goes to Gemini's free tier | `app/core/config.py` refuses prices of 0 in production; `test_production_refuses_the_gemini_free_tier` |
| Turning the assistant off deletes all its chats at once | `assistant_service.set_consent`; `test_turning_off_deletes_every_conversation_at_once` |
