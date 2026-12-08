# SpendScope Product Requirements Document

| | |
|---|---|
| Status | Draft for review |
| Version | 0.3 (review decisions applied 2026-11-30; D-15 approved 2026-12-02; see [DECISIONS.md](DECISIONS.md)) |
| Date | 2026-12-02 |
| Platforms | Android, Windows desktop |
| Related | [ARCHITECTURE.md](ARCHITECTURE.md), [DATABASE.md](DATABASE.md), [API_DOCUMENTATION.md](API_DOCUMENTATION.md), [SECURITY.md](SECURITY.md), [FEATURE_BACKLOG.md](FEATURE_BACKLOG.md) |

## 1. Product summary

SpendScope is a personal finance application that helps an individual understand where their money goes, plan budgets, save towards goals, and get clear answers about their own finances. It runs as a Flutter app on Android and Windows and talks to a single FastAPI backend that stores data in PostgreSQL.

The long-term product combines manual tracking, camera receipt scanning with OCR, automated recurring entries, reports and exports, email notifications, and a personal AI assistant that answers questions using only the signed-in user's data.

## 2. Goals and non-goals

### Goals

1. Make recording income and expenses fast (target: a manual expense in under 10 seconds).
2. Give users an accurate monthly picture: income, spending by category, budget status, savings progress.
3. Keep every user's financial data private and isolated from every other user.
4. Ship a small, reliable MVP first, then add receipt scanning, reports, notifications and AI on top of a stable core.
5. Keep the system simple to run: one backend application, one database.

### Non-goals (for now)

- Moving money, payments, or bank transfers. SpendScope records and analyses; it never initiates transactions.
- Investment advice or regulated financial advice. The AI assistant gives informational answers with a disclaimer.
- Multi-user households or shared budgets (future enhancement).
- iOS, macOS, Linux and web clients (future enhancement; Flutter keeps the option open).

## 3. Target users and personas

| Persona | Description | Key needs |
|---|---|---|
| Student / early-career | Irregular income, tight budget | Quick entry, simple budget, savings goal |
| Salaried professional | Monthly salary, recurring bills | Recurring expenses, monthly report, budget alerts |
| Freelancer | Several income sources | Income source tracking, exports for tax time |
| Household manager | Many small purchases | Receipt scanning, category analytics |

## 4. Feature catalogue

Every idea in the product vision is kept below. Each feature has an ID used in [FEATURE_BACKLOG.md](FEATURE_BACKLOG.md).

### A. Initial MVP

The MVP is the smallest product someone can use every day to track money on Android and Windows.

| ID | Feature | Scope in MVP |
|---|---|---|
| F-01 | User registration and login | Email + password, JWT access token with rotating refresh token, logout, logout everywhere. Email verification and password reset by email arrive in Phase 2 with email integration, and **both are required before public release** (D-21); until then the MVP is a private/closed beta. MVP allows password change while signed in. |
| F-02 | Guided financial onboarding | 3–4 step flow after first login: base currency, locale and time zone (pre-filled INR / en-IN / Asia/Kolkata, changeable), optional profile details, income sources, pick default categories, optional first budget. Every step except currency is skippable. |
| F-03 | Personal financial profile | View and edit profile. All personal fields optional except display name and base currency. |
| F-04 | Income and expense management | Create, view, edit, delete income and expense transactions; filter by date range, type, category; search by note/merchant. |
| F-05 | Manual transaction entry | Fast entry form with amount, type, category, date (defaults today), optional merchant, note, income source. |
| F-06 | Categories | Default category set copied to each user at registration; users can add, rename, recolour, archive. |
| F-07 | Income sources | Named sources (salary, freelance, etc.) linked to income transactions, each with an optional expected amount, frequency and pay day. This is the only place an expected or exact income is recorded, and it is always optional. |
| F-08 | Budget management | Calendar-month budget per category plus an optional overall monthly budget; can repeat each month; shows spent, remaining and percentage. Salary-cycle budgets are future (F-57). |
| F-09 | Savings goals | Create goals with target amount and optional target date; record contributions; progress bar. |
| F-10 | Spending analytics (basic) | Dashboard for the selected month: totals, spending by category, income vs expense, budget status, last 6 months trend. |
| F-11 | Monthly summary (in-app) | In-app monthly summary screen built from the same analytics queries. |
| F-12 | CSV export | Export transactions for a date range as CSV. |
| F-13 | Android and Windows apps | One Flutter codebase; Android phone and Windows desktop layouts. |
| F-14 | Account deletion and data export | User can export all their data and delete their account (privacy baseline). |

### B. Phase 2

Built after the MVP is stable and in use.

| ID | Feature | Scope |
|---|---|---|
| F-20 | Camera-based receipt scanning | Capture with camera or pick from the gallery (or share an image) on Android; pick, drag and drop or paste (Ctrl+V) an image on Windows; receipts and UPI payment screenshots; upload to backend; attach to a transaction. |
| F-21 | OCR extraction | Backend extracts merchant, date, total, tax and (best effort) line items; user reviews and confirms before a transaction is created. |
| F-22 | Recurring expenses and income | Rules (daily, weekly, monthly, yearly with interval); scheduled job creates transactions or reminders; pause, edit, end. |
| F-23 | Monthly financial reports (PDF) | Generated PDF report for a month: summary, category breakdown, budgets, goals, top merchants. |
| F-24 | PDF export | Export transaction lists and reports as PDF. |
| F-25 | Email integration and notifications | Verification email, password reset, budget threshold alerts, upcoming recurring bills, monthly report email. User-controlled preferences. |
| F-26 | Notification preferences | Per-channel (email, in-app) and per-type toggles, quiet hours, monthly report opt-in. |
| F-27 | Personal AI financial chatbot | Chat that answers questions about the user's own data ("How much did I spend on food last month?"), using server-side tools scoped to the authenticated user; can draft an expense from a plain-language message for the user to confirm (F-47). Opt-in with clear consent. |
| F-28 | Budget alerts | In-app and email alerts at 80% and 100% of a budget. |
| F-29 | Advanced analytics | Year view, category trends, merchant breakdown, average daily spend. |

### C. Future enhancements

| ID | Feature | Notes |
|---|---|---|
| F-40 | Offline-first with local SQLite | Local cache and offline entry with sync to the server; schema already prepared with UUIDs, `updated_at` and soft delete. |
| F-41 | Multi-currency | Per-transaction currency with exchange rates and conversion to base currency. |
| F-42 | Accounts / wallets | Track cash, bank accounts and cards separately, with transfers between them. |
| F-43 | Email receipt / statement import | Parse e-receipts or bank statement emails forwarded to the user's SpendScope address. |
| F-44 | Bank statement CSV/PDF import | Import and de-duplicate statement files. |
| F-45 | AI auto-categorisation | Suggest categories for new and OCR transactions. |
| F-46 | AI insights and forecasting | Proactive monthly insights, cash-flow forecast, unusual-spend detection. |
| F-47 | AI actions with confirmation | Let the assistant draft transactions or budgets that the user confirms. |
| F-48 | Biometric app lock | Fingerprint on Android, Windows Hello on Windows. |
| F-49 | Two-factor authentication | TOTP for login. |
| F-50 | Shared / household budgets | Invite members with roles. |
| F-51 | Additional platforms | iOS, macOS, web. |
| F-52 | Push notifications | Firebase Cloud Messaging on Android, Windows toast notifications. |
| F-53 | Debt and loan tracking | Balances, EMI schedules, payoff plans. |
| F-54 | Bill splitting | Split an expense with others and track settlements. |
| F-55 | Tags and attachments | Free-form tags; attach any document to transactions. |
| F-56 | Home-screen widgets | Quick-add and monthly status widgets on Android. |
| F-57 | Salary-cycle budgeting | Budgets that run from a chosen day (for example payday on the 25th) instead of the calendar month. |

## 5. Key user flows

### 5.1 Registration and onboarding (MVP)

1. User opens app → Welcome → "Create account".
2. Enters display name, email, password (strength meter), accepts terms and privacy notice.
3. Backend creates the user, copies default categories, creates empty profile and default notification preferences, returns tokens.
4. Onboarding step 1: base currency, locale and time zone, pre-filled with INR, en-IN and Asia/Kolkata (India defaults, D-15) and changeable. Required.
5. Step 2: optional profile (occupation, employment type, household size, financial goals). No income question here. "Skip" visible.
6. Step 3: add income sources, optionally with expected amount and pay day (whole step optional).
7. Step 4: optional first monthly budget.
8. Lands on dashboard with an empty state that prompts "Add your first expense".

### 5.2 Add an expense manually (MVP)

1. Tap the "+" button (Android FAB, Windows toolbar button or Ctrl+N).
2. Enter amount (numeric keypad), choose category (recent categories first), date defaults to today.
3. Save. Dashboard and budget progress refresh.

### 5.3 Scan a receipt (Phase 2)

1. Tap "Scan receipt" → camera (Android) or file picker (Windows).
2. Image is uploaded; status shows "Reading receipt…".
3. Review screen pre-filled with merchant, date, total, suggested category; user edits and confirms.
4. Transaction is created and linked to the receipt image.

### 5.4 Ask the AI assistant (Phase 2)

1. User enables the assistant once (consent screen explains what data is used and where it is sent).
2. Asks a question; backend uses scoped tools to fetch aggregates for that user only and answers with numbers and date ranges stated.
3. Conversation is stored; user can delete any conversation.

## 6. Functional requirements (MVP)

| ID | Requirement |
|---|---|
| FR-01 | Email must be unique (case-insensitive). Passwords must be at least 10 characters and checked against a common-password list. |
| FR-02 | Access tokens expire after 15 minutes; refresh tokens after 30 days and rotate on every use. |
| FR-03 | All amounts are positive decimals with at most 2 fractional digits for MVP currencies; the transaction type gives the direction. |
| FR-04 | A transaction belongs to exactly one user and references a category owned by the same user. |
| FR-05 | A category that is in use (it has sub-categories, transactions or budgets) cannot be deleted; the app explains why and offers to archive it instead. Nothing is archived without the user choosing it (D-24). |
| FR-06 | Budgets are calendar-month budgets: calculated from expense transactions in the budget's category whose local date falls in that calendar month. Only one budget per category per month (and one overall budget per month) can exist; the database enforces this. |
| FR-07 | Savings goal progress equals the sum of its contributions. |
| FR-08 | Lists are paginated (default 50, max 200). |
| FR-09 | CSV export contains only the requesting user's transactions for the chosen range. |
| FR-10 | Any request for another user's resource returns 404 (not 403) so existence is not revealed. |
| FR-11 | Account deletion removes or anonymises all user data within 30 days and revokes all sessions immediately. |
| FR-12 | Registration requires only email, password and display name. Income, date of birth and all other personal details are optional and never required to use the app. |
| FR-13 | Public release requires working email verification and password reset (D-21). |

## 7. Non-functional requirements

| Area | Requirement |
|---|---|
| Performance | API p95 under 300 ms for CRUD and dashboard queries at 10k transactions per user. App cold start under 3 s on a mid-range Android phone. |
| Reliability | No financial data loss: all writes are transactional; daily database backups once hosted. |
| Security and privacy | See [SECURITY.md](SECURITY.md). TLS in transit, hashed passwords, per-user isolation, no secrets in the app. |
| Accuracy | No floating-point money anywhere: `NUMERIC` in PostgreSQL, `Decimal` in Python, decimal strings in JSON, `Decimal` in Dart. |
| Accessibility | Material 3, minimum 48 dp touch targets, screen-reader labels, supports system font scaling, colour is never the only signal. |
| Localisation | Currency and date formatting by locale; UI strings externalised for future translation. |
| Maintainability | Modular monolith, typed Python, tests for every service; database migrations with Alembic. |
| Observability | Structured logs without personal financial data; request IDs; health endpoint. |

## 8. Success metrics

- Day-7 retention of onboarded users.
- Median time to add a manual transaction.
- Percentage of users with at least one budget after the first week.
- (Phase 2) OCR confirmation rate without edits; AI answers rated helpful.

## 9. Assumptions

- One person per account; one base currency per user in MVP.
- **Primary market (approved 2026-12-02, D-15): India.** Defaults: currency INR, locale en-IN, time zone Asia/Kolkata. Currency, locale and time zone stay configurable per user. The privacy baseline is India's Digital Personal Data Protection Act 2023.
- The backend will be reachable over HTTPS from Android devices once hosted; during development the Android emulator reaches the local backend at `10.0.2.2`.
- Users have connectivity for MVP; offline support comes with F-40.

## 10. Open questions

Tracked in [DECISIONS.md](DECISIONS.md). Still open:

1. AI, OCR, email and hosting providers (deliberately deferred; provider-independent interfaces are kept).
2. Whether sending aggregated financial data to an external LLM is acceptable once a provider is chosen.
