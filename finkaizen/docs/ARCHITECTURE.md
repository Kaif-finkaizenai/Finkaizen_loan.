# FINKAIZEN – Architecture & Design Pack (Streamlit edition)

> Finkaizen Demo Environment – Simulated Financial Data. No real bureau, bank, PAN, Account Aggregator or OTP provider is contacted.

**Note on the two reference diagrams:** only the written brief reached the build; the two images did not. Everything below is derived from the brief's own flow and team list. If your diagrams differ, send them and the matrices can be adjusted – the engine is data-driven.

## 0. What was corrected / completed versus the brief's naive flow

| Gap in the original flow | Resolution in Finkaizen |
|---|---|
| "Loan Criteria ???" | Product-owned **Loan Criteria Engine** (`loan_products` + `loan_criteria`), read live by Eligibility and Decision engines |
| Consent came after account creation but bureau could be pulled first | Hard gate: **OTP → Consent → Bureau**. The API returns 409 if skipped |
| Eligibility needs credit + banking, but loan selection came before bank data | Order fixed: Bureau → Bank → *then* Loans For You → Eligibility |
| Documents listed per product but "Bank Statement" uploaded twice | Bank statement is **one record**: the AA/PDF/CSV step auto-fulfils the BANK_STATEMENT document |
| Two bank-data routes → two data shapes | Both routes normalise into **one transaction schema** before scoring |
| 7 departments → risk of 7 data silos | One customer → one application_id → **role-filtered views** of the same rows |
| Decision had only APPROVE/REJECT | **APPROVE / MANUAL REVIEW / REJECT**, with an underwriter override (mandatory remarks) |
| NACH before decision | NACH only after approval **and offer acceptance**; disbursal blocked until mandate ACTIVE |
| No servicing stage detail | EMI schedule (amortisation), repayments, bounce, DPD buckets, collection cases and alerts |

## 1. Final end-to-end architecture

```
                 ┌────────────────────────── Streamlit app (app.py) ───────────────────────────┐
                 │  Login / Register / Demo logins      st.navigation -> pages by ROLE          │
                 │  ui/customer_pages.py (8 screens)    ui/staff_pages.py (10 team screens)    │
                 │  ui/charts.py (Plotly)               ui/common.py (sessions, badges, errors)│
                 └───────────────┬────────────────────────────────────────────────────────────┘
                                 │ plain Python calls (no HTTP layer)
                 ┌───────────────▼────────────────────────────────────────────────────────────┐
                 │  core/services/journey.py  – orchestrator: ONLY place business state changes │
                 │  core/services/queries.py  – read models for dashboards / lists              │
                 │  core/services/views.py    – role-filtered view of ONE application           │
                 └──┬───────────┬────────────┬──────────────┬─────────────┬───────────────────┘
    simulated       │           │            │              │             │
    external APIs ┌─▼────────┐ ┌▼───────────┐ ┌▼───────────┐ ┌▼───────────┐ ┌▼──────────┐
                  │api_      │ │scoring_    │ │eligibility │ │decision_   │ │emi.py     │
                  │registry  │ │models.py   │ │_engine     │ │engine      │ │(EMI,      │
                  │bureau_   │ │bureau+bank │ │(criteria)  │ │(risk+final)│ │amortise)  │
                  │mock, AA, │ │(pluggable) │ │            │ │            │ │           │
                  │OTP, docs │ └────────────┘ └────────────┘ └────────────┘ └───────────┘
                  └──┬───────┘     statement_pipeline.py (AA | PDF | CSV -> common format)
                     │
                 ┌───▼────────────────────────────────────────────────────────────────────────┐
                 │ SQLAlchemy -> SQLite (default) / PostgreSQL   25 tables, application_id key │
                 └────────────────────────────────────────────────────────────────────────────┘
```

Design rules: (1) pages never change business state themselves – they call `journey.py`; (2) every external call goes through `api_registry.call_api`, which writes `audit_logs` (this powers the Tech monitoring screen and the outage simulator); (3) scorecards and engines are pure functions of stored data, so they can be re-run or replaced; (4) permissions live in `core/security.py` and decide which sections of the shared application each role receives.

## 2. Corrected flowchart

```
CUSTOMER ─► Register (profile) ─► CUSTOMER ID + APPLICATION ID ─► Welcome popup
   │
   ▼
OTP: mobile ✓ + email ✓ ──► CONSENT (versioned, timestamped) ──► [GATE]
   │
   ▼
BUREAU API (PAN+DOB) ─► bureau_reports ─► BUREAU SCORECARD ─► credit_scores (risk 0-100)
   │
   ▼
BANK DATA:  A) Account Aggregator (HDFC/SBI/ICICI/IDFC)   B) PDF / CSV upload
                      └────────────┬────────────┘
                                   ▼
                    COMMON TRANSACTION FORMAT ─► BANKING SCORECARD ─► banking_scores
   │
   ▼
PROFILE COMPLETE ─► LOANS FOR YOU (Product criteria × profile) ─► SELECT LOAN
   │
   ▼
ELIGIBILITY ENGINE ─► ELIGIBLE / CONDITIONAL / NOT ELIGIBLE (+ reasons)
   │
   ▼
DOCUMENTS: upload ─► verification (name, DOB, number, validity, readability, duplicate)
   │
   ▼
APPLICATION REVIEW ─► FINAL SUBMISSION ─► RISK ENGINE ─► DECISION ENGINE
   │                                                   ┌──────┴───────┬────────────┐
   ▼                                              APPROVED      MANUAL_REVIEW   REJECTED
Accept offer ─► LOAN ACCOUNT + EMI SCHEDULE                          │ underwriter
   │                                                            approve/reject (remarks)
   ▼
NACH: register ─► submitted ─► bank verification ─► ACTIVE ─► FINANCE DISBURSAL
   │
   ▼
EMI cycle ─► PAID / BOUNCE ─► DPD buckets (1-30 / 31-60 / 60+) ─► COLLECTION CASES + ALERTS
```

Timeline stages (19) stored as `STAGE:*` audit events: Account Created → OTP Verified → Consent → Bureau Verification → Bureau Scorecard → Bank Verification → Banking Scorecard → Profile Completed → Loan Selected → Eligibility Check → Document Upload → Document Verification → Application Review → Final Submission → Risk Assessment → Loan Decision → NACH → EMI → Collection.

## 3. Department responsibility matrix

| Department | Owns | Reads | Acts (write) | Cannot see |
|---|---|---|---|---|
| **Sales** | Onboarding, profile, consent, documents chase | Profile, consent, product selection, documents, timeline | – (read; customer drives journey) | Bureau, scores, risk, finance |
| **Credit Risk** | Bureau & banking scorecards, risk, eligibility, decision | Profile (full PAN), bureau, credit score, banking, risk, eligibility, decision, documents | **Manual decision** (approve/reject with remarks) | Collections, NACH, finance detail |
| **Bank Ops / NACH** | Mandates, EMI schedules | Loan terms, mandate, EMI split, decision summary | **Activate / fail / cancel mandate** | Bureau, banking, PAN |
| **Collection** | Repayment, DPD, bounces | Loan position, EMI, repayments, collection case | **Mark EMI paid, add notes, PTP status** | Bureau, banking, eligibility |
| **Product** | Products & criteria, ROI, tenure, docs | Product selection, eligibility summary | **Create / edit products** | Customer PII, bureau |
| **Finance** | Pricing, exposure, disbursal | Income, balances (avg/min/max), loan economics, EMI | **Disburse**, EMI calculator | Bureau detail, transactions |
| **Tech / IT** | Platform health | API monitor, DB table counts, audit | **Take APIs down/up (simulated outage)** | Customer data, financials |

Permissions live in `core/security.py` (`PERMISSIONS`) and are enforced in the data layer, not just hidden in the UI: `views.build_view` returns only the sections a role may see, and write actions check the permission.

## 4. Customer journey (UI screens, in order)

Welcome → Register (popup with Customer ID + Application ID) → **Verify & Consent** (OTP boxes, timer, resend, change contact; consent letter) → **Credit Bureau** (fetch, report, scorecard) → **Bank Data** (AA or PDF/CSV, charts) → **Loans For You** (filters, cards, eligibility modal) → **Documents** (status per document + check details) → **Review & Decision** (submit; decision card; accept offer) → **My Loan** (NACH stages, EMI schedule, repayments).

## 5. Internal team journey

1. *Sales* opens an application to follow documents/consent. 2. *Credit Risk* works the queue (`MANUAL_REVIEW`), reads bureau/banking/eligibility, approves or rejects with remarks. 3. *Bank Ops* activates the mandate once the bank responds. 4. *Finance* disburses once the mandate is ACTIVE. 5. *Collection* works DPD alerts after the due-date cycle. 6. *Product* tunes criteria – effect on next eligibility run is immediate. 7. *Tech* monitors APIs, can simulate an outage (customer then sees a clear 503).

## 6. Database ER structure

```
roles ──< users ──1:1── customers ──1:N── applications (application_id = business key)
                                              │
   ┌──────────┬───────────┬──────────┬────────┴─┬────────────┬──────────────┬─────────────┐
 otp_       consents   bureau_    credit_    bank_       loan_        documents ──< document_
 verifications          reports    scores     accounts    eligibility                verifications
                                                │              ▲ product_id
                                           bank_statements     │
                                                │         loan_products ──1:1── loan_criteria
                                           transactions
 banking_scores   risk_assessments   loan_decisions
                                              │ approved
                                         loan_accounts ──< emi_schedules
                                              │         ──< repayments
                         nach_mandates        └──1:1── collection_cases          audit_logs (everything)
```
25 tables: customers, applications, otp_verifications, consents, bureau_reports, credit_scores, bank_accounts, bank_statements, transactions, banking_scores, loan_products, loan_criteria, loan_eligibility, documents, document_verifications, risk_assessments, loan_decisions, loan_accounts, nach_mandates, emi_schedules, repayments, collection_cases, audit_logs, users, roles. (`core/models.py`)

Common transaction format (`transactions`): `transaction_id, transaction_date, description, transaction_type, amount, balance, category, merchant, reference_number` (+ `application_id`, `statement_id`).

## 7. Service (API) architecture

There is no HTTP server in the Streamlit version; the "API" is the Python service layer. The simulated external APIs are real, separate modules so they can be swapped for live providers.

| Layer | Module / function |
|---|---|
| Journey (write) | `journey.register`, `send_otp`, `verify_otp`, `give_consent`, `run_bureau`, `run_bank_aa`, `upload_statement`, `select_loan`, `check_eligibility`, `upload_document`, `verify_document`, `review_summary`, `submit_application`, `manual_decision`, `accept_offer`, `setup_nach`, `nach_action`, `disburse`, `record_emi`, `run_due_cycle` |
| Read models | `queries.overview`, `banking_payload`, `loans_for`, `decision_payload`, `loan_payload`, `dashboard`, `applications`, `nach_list`, `finance_list`, `collection_list`, `collection_alerts`, `tech_apis`, `audit_logs` |
| Role view | `views.build_view(db, app, role)` – returns only permitted sections |
| Simulated external | `bureau_mock.fetch_report`, `statement_pipeline.aa_fetch`, OTP / NACH / document-verification stubs, all wrapped by `api_registry.call_api` |

## 8. Loan criteria engine

Per product (`loan_criteria`): min/max age, min monthly income, employment types, min credit score, min banking score, max DTI %, max risk category, required documents, `review_credit_buffer`; product-level: amount range, tenure range, ROI range, **risk-based pricing** (LOW/MEDIUM/HIGH → ROI), processing fee %. Personal Loan is live (₹50K–₹10L, 12–60 m, 11.5–18 %, score ≥ 700, banking ≥ 65, DTI ≤ 50 %); Home, Vehicle, Education, Business and Consumer are configured but "Not launched" – the Product team switches them on in the UI.

## 9. Credit risk scorecard (`scoring_models.RuleBasedBureauModel`)

Risk points (0 best → 100 worst): credit score 35 · DPD 15 · repayment history 15 · utilisation 10 · outstanding vs income 10 · enquiries 8 · write-offs/settlements 10 · age & profession 3. Categories: <25 LOW, <50 MEDIUM, else HIGH. Measured on the demo data: A (782) → 15/100 LOW, B (704) → 38/100 MEDIUM, C (612) → 77/100 HIGH.
**Replacing with ML:** implement `score(features)->{risk_score,risk_category,breakdown}`, register it in `MODELS`, set `BUREAU_MODEL=<key>`.

## 10. Banking scorecard (`RuleBasedBankingModel`)

Points (0–100 best): salary consistency 20 · expense-to-income 20 · balance adequacy 15 · bounces 15 · EMI burden 15 · minimum balance 5 · cash dependency 5 · recurring regularity 5. ≥75 GOOD, ≥55 FAIR, else POOR. Demo outcomes: A ≈ 82 (GOOD/LOW), B ≈ 69 (FAIR/MEDIUM), C ≈ 52 (POOR/HIGH). Note: C's score is above the brief's illustrative 48 because its statement is generated, not hand-tuned; it is still POOR/HIGH and fails the 65 cut-off. Charts: income vs expenses, balance trend, salary vs EMI.

## 11. Eligibility engine

Checks: age, income (bank-verified), employment, credit score (warn within buffer of cut-off), banking score, repayment history, risk category, DTI = (existing EMI + new EMI) / income. Existing EMI = max(bureau obligations, bank EMI debits). Any **fail → NOT_ELIGIBLE**; any **warn → CONDITIONALLY_ELIGIBLE**; else ELIGIBLE. Also returns offered ROI (risk-priced), estimated EMI and the **maximum amount within the DTI cap** (inverse EMI formula). Every check carries a plain-language reason shown to the customer.

## 12. Decision engine

`risk = 45 % bureau risk + 35 % (100 − banking score) + 20 % DTI pressure` → LOW <30, MEDIUM <55, HIGH.
- **REJECT:** any hard fail or HIGH combined risk.
- **MANUAL REVIEW:** any warning, MEDIUM risk, rejected documents.
- **APPROVE:** all clean → amount = min(requested, policy maximum); ROI from product grid; EMI computed.
Credit Risk can overrule a MANUAL REVIEW with mandatory remarks (audited).
Finance maths: `EMI = P·r·(1+r)^n / ((1+r)^n − 1)`, `r = ROI/12/100`. ₹5,00,000 @ 12.5 % / 36 m → **₹16,727** (total interest ₹1,02,165). (The brief's ₹16,700 / ₹1,01,200 are rounded illustrations.)

## 13. UI screen list

Public: Login, Create account (with welcome popup), Demo logins (one-click roles). Customer: My Journey, Verify & Consent, Credit Bureau, Bank Data, Loans For You (+eligibility modal), Documents, Review & Decision, My Loan (NACH/EMI). Internal: Dashboard, Applications, Application detail (role-filtered), Loan Products (CRUD), NACH & EMI, Finance (+calculator), Collections (+alerts), APIs & Monitoring, Audit Logs, Roles & Access.

## 14. Role-based dashboards

All internal roles share KPIs (applications, approved, manual review, rejected, pending documents, avg credit/banking score, disbursement, collections, overdue) and charts (status donut, score distribution, DPD buckets, lifecycle funnel). The navigation and the application detail differ by role.

## 15. Folder structure

```
finkaizen/
├── app.py                    entry point: login, registration, role-based navigation
├── requirements.txt   run.bat   run.sh   README.md
├── .streamlit/config.toml    theme
├── core/                     business logic (no UI code)
│   ├── config.py database.py models.py security.py errors.py serializers.py seed.py
│   └── services/  journey.py  queries.py  views.py  api_registry.py  bureau_mock.py
│                  statement_pipeline.py  scoring_models.py  eligibility_engine.py
│                  decision_engine.py  document_verification.py  emi.py
├── ui/                       Streamlit screens
│   ├── common.py  charts.py  customer_pages.py  staff_pages.py
├── sample_data/              generate_samples.py + statement_*.csv|pdf
├── tests/test_app.py         lifecycle + RBAC + every page rendered per role
└── docs/                     ARCHITECTURE.md  STEP_BY_STEP_GUIDE.md
```

## Honest limitations

- All external services are simulated; document verification is rule-based on file names, not OCR; PDF parsing supports text-based statements only.
- The UI is Streamlit (Python only) – chosen for easy setup. It is a prototype UI; login state lives in the browser session, not JWT.
- SQLite is the default for zero-setup; PostgreSQL works by setting `DATABASE_URL` (not exercised in the automated test).
- DPD values in the seeded loans depend on today's date.
