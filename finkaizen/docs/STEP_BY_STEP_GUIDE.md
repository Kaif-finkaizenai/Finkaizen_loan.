# FINKAIZEN (Streamlit) – Step-by-Step Guide

Part A installs and runs the app. Part B walks the full lifecycle. Part C shows how to extend it.

> **Finkaizen Demo Environment – Simulated Financial Data.** No real credentials or customer data are used anywhere.

---
## PART A – Set up and run

### Step 1 – Install Python
- Need **Python 3.10 or newer** (tested on 3.13). Download from https://www.python.org/downloads/
- **Windows:** during install tick **"Add python.exe to PATH"**.
- Check: open a terminal (Windows: Command Prompt) and run `python --version` (Mac/Linux: `python3 --version`).
- No Node.js, no Docker, no database server needed.

### Step 2 – Unzip
Unzip `finkaizen_streamlit.zip` anywhere (e.g. Desktop). You get a `finkaizen/` folder containing `app.py`, `core/`, `ui/`, `docs/`, `run.bat`, `run.sh`.

### Step 3 – Easiest way: one click
- **Windows:** double-click `run.bat`
- **Mac/Linux:** open a terminal in the folder, run `chmod +x run.sh && ./run.sh`

It creates a virtual environment, installs the packages (first time takes 1–3 minutes), creates the database, seeds demo data and starts the app. Your browser opens **http://localhost:8501**. Keep the black terminal window open while you use the app; press `Ctrl+C` to stop.

### Step 3 (alternative) – Manual commands
```bash
cd finkaizen
python -m venv .venv
# Windows:   .venv\Scripts\activate
# Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m streamlit run app.py
```

### Step 4 – (Optional) PostgreSQL
SQLite is the default and needs nothing. For PostgreSQL:
```bash
pip install psycopg2-binary
# Windows:   set DATABASE_URL=postgresql+psycopg2://user:pass@localhost:5432/finkaizen
# Mac/Linux: export DATABASE_URL=postgresql+psycopg2://user:pass@localhost:5432/finkaizen
python -m streamlit run app.py
```
Tables and demo data are created on first start.

### Step 5 – Reset the demo
Stop the app, delete `finkaizen.db` and the `uploads/` folder, start again. Demo data is re-seeded.

### Step 6 – Run the automated test (optional)
```bash
python tests/test_app.py
```
It runs a full customer lifecycle, role-permission checks and renders every page headlessly.

---
## PART B – Walk through the platform

Password for **all** demo users: `demo1234`. The login page has a **Demo logins** tab with one-click buttons.

### Step 7 – Look at the pre-seeded scenarios (as Credit Risk)
Demo logins → **Credit Risk** → *Applications*.

| Customer | Bureau | Banking | Result |
|---|---|---|---|
| Aarav Mehta | 782 | ≈ 82 | **Approved** – ₹5,00,000 @ 12.5 %, 36 m, EMI ≈ ₹16,727 |
| Neha Sharma | 704 | ≈ 69 | **Manual review** |
| Rahul Verma | 612 | ≈ 52 | **Rejected** |

Other seeded customers: Priya (bounced EMI), Vikram (repeated bounces), Sunita (60+ DPD), Meera (stuck at documents), Karan (just registered).
Open an application to see bureau report, scorecards, banking charts, eligibility, risk and decision.

### Step 7b – Dark-sidebar dashboard UI, Mobile OTP login and sample data
- Login page shows two floating credit-card visuals and has four tabs: **Login**, **Mobile OTP**, **Create account**, **Demo logins**.
- **Mobile OTP:** enter `9820011111` (Aarav) → *Send OTP*. A fake SMS appears and the code `123456` is **auto-filled** in the boxes and the field → *Verify & Login*. Registration OTPs (mobile and e-mail) auto-fill the same way.
- Dashboards include extra *sample data* sections (portfolio trends, regional report, product mix, activity heatmap, team workload) from `core/demo_data.py`, marked "sample data". Edit that file to change them.
- 14 seeded customers in total (Ishita, Arjun, Fatima, Rohan, Divya, Aditya were added for a fuller demo).

### Step 8 – Make a manual-review decision
As Credit Risk open **Neha Sharma** → *Approve* or *Reject* → remarks are mandatory → confirm. Then log out and log in as Neha (Demo logins) → *Review & Decision* to see the outcome and accept the offer.

### Step 9 – Run a brand-new customer journey
1. **Create account** tab. Use PAN `ABCPA1111A` (strong), `ABCPB2222B` (medium) or `ABCPC3333C` (weak). Mobile: 10 digits starting 6–9. A popup shows your **Customer ID** and **Application ID**.
2. **Verify & Consent:** send OTP – the demo OTP `123456` is shown on screen (no SMS is sent). Verify mobile and e-mail, then give consent.
3. **Credit Bureau:** fetch the report; see the report and scorecard.
4. **Bank Data:** choose *Account Aggregator* (pick a bank) **or** upload a file from `sample_data/` (`statement_good.pdf`, `statement_medium_layout1.csv`, `statement_weak_layout2.csv` …). PDF and both CSV layouts all become one common transaction table.
5. **Loans For You → Eligibility:** change the amount; see ✓ pass / ⚠ warn / ✕ fail reasons and the maximum eligible amount. Start the application.
6. **Documents:** upload any file per document. To see a rejection, name the file with `blur`, `expired`, `mismatch` or `dup` (e.g. `pan_blur.pdf`).
7. **Review & Decision:** submit → Approved / Manual review / Rejected with reasons.
8. If approved: accept offer → *My Loan* → set up NACH.

### Step 10 – Finish the lifecycle as internal teams
| Order | Log in as | Do |
|---|---|---|
| 1 | NACH / Bank Ops | Verify & activate the mandate |
| 2 | Finance | **Disburse** (blocked until mandate is Active) |
| 3 | Collection | See DPD buckets, mark EMI paid, add notes / promise-to-pay, run the demo debit cycle |
| 4 | Product | Edit Personal Loan (e.g. min credit score 750) – eligibility changes for customers |
| 5 | Tech / IT | *APIs*: take down the Bureau API, try the bureau step as a customer (clear error), restore. See *Audit* and *RBAC* |
| – | Sales | Sees profile, consent, documents, timeline – **not** bureau or scores |

### Step 11 – See role-based access
Open the same application as Credit Risk, Finance and Collection: each sees only its permitted sections. The *RBAC* page (Tech login) shows the matrix.

---
## PART C – Customise and extend

### Step 12 – Change scorecards
`core/services/scoring_models.py`: edit weights in the rule-based models, or add a class with `score(features)` returning the same keys, register it in `MODELS`, and set env vars `BUREAU_MODEL` / `BANKING_MODEL`.

### Step 13 – Add a loan product
Use *Products → New product* (Product login) or edit `core/seed.py`. A product is data only: amounts, tenure, ROI grid, criteria, documents.

### Step 14 – Plug in real providers
Replace the function passed to `api_registry.call_api` in `core/services/journey.py` (`bureau_mock.fetch_report`, `statement_pipeline.aa_fetch`). Keep the returned shape and read credentials from environment variables. Do this only with proper agreements, consent handling and security review.

### Step 15 – Regenerate sample statements
`python sample_data/generate_samples.py`

---
## Troubleshooting
| Symptom | Fix |
|---|---|
| `python` not recognised | Reinstall Python with "Add to PATH"; Mac/Linux use `python3` |
| `streamlit` not recognised | Use `python -m streamlit run app.py` |
| Port 8501 busy | `python -m streamlit run app.py --server.port 8502` |
| PowerShell blocks `activate` | Use Command Prompt, or `Set-ExecutionPolicy -Scope Process Bypass` |
| `pip` "externally-managed-environment" | Use the virtual environment (Step 3) |
| Want a clean slate | Step 5 |
| "Service unavailable (simulated outage)" | Tech user took an API down – restore it in *APIs* |
| Overdue days (DPD) look different | They are computed from today's date |

**Limitations:** all external APIs are simulated; document verification is file-name based; PDF parsing is text-only; SQLite default. Demo passwords and the visible OTP are for demonstration only – do not deploy as-is or enter real data.
