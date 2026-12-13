# SpendScope Privacy Notice

Version 2026-12-13 · Last updated 13 December 2026. Written for India's Digital Personal Data Protection Act, 2023 (the "DPDP Act").

## In short

- SpendScope helps you record and understand your money. It **never moves money** and never asks for your bank, card or UPI login.
- You decide what to record. We use it only to run SpendScope for you.
- We do **not** sell your data, show ads, or use your data to train AI models.
- You can download all your data, correct it, or delete your account at any time from **More → Your data**.
- Receipt scanning and the AI assistant are **optional** and **off until you turn them on**.
- If you turn on the AI assistant, your questions and the figures needed to answer them are sent to **Google's Gemini API**, which may process them **outside India** (sections 3 and 5).

## 1. Who we are

SpendScope is developed and provided by Mugesh M, an individual developer based in Chennai, Tamil Nadu, India ("we", "us"). Under the DPDP Act, we are the **Data Fiduciary** for the personal data described here, and you are the **Data Principal**.

- **Questions about this notice or your data:** privacy@spendscope.app
- **Grievance Officer:** Mugesh M, Grievance Officer, privacy@spendscope.app. See section 9.

## 2. What we collect and why

| What | Examples | Why we need it | Required? |
|---|---|---|---|
| **Account details** | Email address, display name, password (stored only as a one-way hash, never readable), when you signed up and last signed in, which version of these terms you accepted and when | To create your account, sign you in, keep it secure, and record your consent | Yes |
| **Profile** | Currency, time zone, language and country; optionally your first and last name, date of birth, occupation, employment type, household size, dependents and a note about your goals | To show amounts, dates and categories correctly; the optional details help you plan and are never required | Currency, time zone and language only |
| **Financial records you enter** | Income and expenses (amount, date, category, merchant, note, payment method), your categories and income sources, monthly budgets, savings goals and the money you add to or withdraw from them | This is the service: lists, totals, budgets, goals, charts, reports and exports | Only what you choose to enter |
| **Sign-in sessions** | A name for each device you sign in on, when each session started and ends | To keep you signed in, and to sign out every device when you change your password or delete your account | Yes |
| **Settings** | Notification choices and your consent choices for optional features | To respect your choices | Yes |
| **Technical records** | Each request's time, the feature used, and whether it worked, with a random request ID. Your IP address is held briefly in memory to stop password-guessing attacks and is **not stored**. Request contents (amounts, notes, passwords) are **never** logged. | To keep SpendScope secure and working, and to investigate faults | Yes |

We do not collect your contacts, location, photos (unless you choose a receipt image), bank statements, or bank, card or UPI credentials.

## 3. Optional features (separate consent)

These features are planned and are not yet available. They will stay off until you turn them on, and you can turn them off at any time. Turning one off does not affect the rest of SpendScope.

**Receipt and UPI screenshot scanning.**

- **What you provide:** you photograph a receipt (Android) or pick, drop or paste an image (Windows), including screenshots of UPI payments.
- **What we read from it:** the merchant or payee, date, amount and, for UPI, the transaction reference.
- **You confirm first:** nothing is saved until you check the details and tap Save.
- **Masking:** UPI IDs and phone numbers that appear in a screenshot are masked before the extracted text is stored.
- **Storage:** images are stored privately, shown only to you, and deleted when you delete the receipt or your account.
- **Cloud services:** if scanning uses an outside service, we will ask for your **separate consent** first and name the service.

**AI assistant.**

- **What you can do:** ask questions such as "How much did I spend on food last month?", or type "Spent 450 on groceries".
- **Who answers:** Google's **Gemini API** (Google LLC), the AI provider. SpendScope looks up only your own records and sends Google your question with the minimum figures needed to answer it.
- **Sent to Google:** your messages, with the earlier messages of the same chat; totals for a period (income, spending, savings rate and spending by category); the names of your categories, and your budgets and savings goals with their amounts and dates; today's date, your time zone and your currency.
- **Never sent to Google:** notes on your transactions and goal contributions; your transactions one by one, with their merchants and payees; your name, email, date of birth and password; receipt and UPI screenshot images, and the text read from them.
- **What Google does with it:** Google uses it to answer, and does not use it to improve its products or train its models. It keeps your messages and its answers for 55 days to detect misuse, and authorised Google employees may review those flagged as possible misuse. It may process them outside India (section 5).
- **Drafts only:** an expense you describe becomes a draft that you confirm before it is saved.
- **Retention:** conversations are kept in SpendScope for 180 days unless you delete them sooner. Turning the assistant off deletes all of them at once.
- **Advice:** answers can be wrong, and are for information only, not financial advice.

## 4. Who we share data with

We share personal data only with service providers who process it for us under contract, and only for the purposes above. Today there are two:

- **Microsoft Azure** hosts the SpendScope server, the database with its backups, and the technical records, in Azure's Central India region. It processes them only to provide that service to us, under its data processing terms.
- **Google** (Google LLC), through its **Gemini API**, receives what section 3 lists for the AI assistant, and only if you turn the assistant on. It processes it to answer your questions, under Google's terms for the paid Gemini API, and does not use it to improve its products.

Before any other service provider receives your data (for example for email, or for receipt scanning if it ever uses an outside service), we will name it here, with what it receives. We may also disclose data when Indian law requires it.

## 5. Where your data is stored

Your data is stored in India, in Microsoft Azure's Central India region (Pune, Maharashtra).

**The AI assistant is the exception.** If you turn it on, what section 3 lists is sent to Google's Gemini API, which may process it, and keep it for 55 days, **outside India**, in any country where Google or its agents have facilities. Your records themselves stay in India: Google receives only your messages and the figures needed to answer them. If you prefer that nothing leaves India, keep the assistant off; the rest of SpendScope works without it.

If any other data is ever processed outside India, we will update this notice first. We transfer data outside India only where the DPDP Act allows it.

## 6. How long we keep it

| Data | Kept for |
|---|---|
| Your account and everything in it | While your account exists. If you delete your account, everything is permanently erased 30 days later (see section 7). |
| Items you delete in the app (for example a transaction) | Hidden from you at once, and permanently erased 30 days later |
| Receipt and screenshot images (when available) | Until you delete them or your account |
| AI conversations (when available) | 180 days, or less if you delete them |
| Copies of AI assistant messages at Google (when available) | 55 days, to detect misuse |
| Technical records | 90 days |
| Data exports you download | Created on request and not kept by us |
| Backups | Made automatically by our database service and kept for 35 days, so deleted data also disappears from them within 35 days |

## 7. Deleting your account (and changing your mind)

You can delete your account from **More → Your data → Delete account**. We ask for your password and for you to confirm. Then:

1. **Straight away:** you are signed out on every device, and nobody can use the account.
2. **For 30 days:** your data is kept so that you can change your mind. **Signing in again with your password within 30 days cancels the deletion** and restores everything as it was.
3. **After 30 days:** your account and all its data are permanently erased, and cannot be recovered.

We suggest downloading your data first (**More → Your data → Download all my data**).

## 8. Your rights

Under the DPDP Act you can:

- **Get a copy and a summary of your data**, including who it was shared with. Download everything yourself from **More → Your data**, or ask us.
- **Correct or update** your data. Most of it you can edit directly in the app.
- **Erase** your data, by deleting items or your whole account (section 7).
- **Withdraw consent** as easily as you gave it. Turn off an optional feature in the app, or delete your account. Withdrawing consent does not affect processing that happened before.
- **Nominate** someone to exercise these rights for you if you die or cannot act yourself. Write to privacy@spendscope.app.
- **Raise a grievance** with us (section 9), and then, if you are not satisfied, complain to the **Data Protection Board of India**.

## 9. Grievances

Contact our Grievance Officer, Mugesh M, at privacy@spendscope.app. We will acknowledge your message and respond within 30 days. If you are not satisfied with our response, you can complain to the Data Protection Board of India.

## 10. How we protect your data

- Passwords are stored only as strong one-way hashes (Argon2id).
- Each person's data is strictly separated from everyone else's, and this is tested on every change.
- Sign-in tokens are kept in your device's secure storage.
- Connections are encrypted in transit (HTTPS).
- Sensitive details are never written to our technical records.

If a personal data breach happens, we will inform you and the Data Protection Board of India as the DPDP Act requires.

## 11. Age

SpendScope is for people aged **18 or over**. When you sign up, you confirm that you are 18 or older; existing users confirm it when they accept this version. We do not knowingly collect data from anyone under 18.

## 12. Changes to this notice

If we change this notice in a way that affects how your data is used, we will show you the new version in the app and ask you to accept it before you continue. Each version is dated and numbered; this is version 2026-12-13.
