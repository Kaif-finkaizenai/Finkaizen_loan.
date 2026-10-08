# FINKAIZEN – Digital Loan Management System (Streamlit prototype)

Customer → Application → Verification → Bureau → Banking data → Risk → Eligibility → Documents → Decision → NACH/EMI → Collection.
One customer, one **Application ID**, seven internal team views. *Finkaizen Demo Environment – Simulated Financial Data.*

## Run (3 steps)
1. Install Python 3.10+ (tick "Add Python to PATH" on Windows).
2. Windows: double-click **run.bat**   ·   Mac/Linux: `./run.sh`
3. Browser opens at **http://localhost:8501** → *Demo logins* tab → click a user.

Manual way: `pip install -r requirements.txt` then `streamlit run app.py`.
Full guide: `docs/STEP_BY_STEP_GUIDE.md` · Design pack: `docs/ARCHITECTURE.md` · Tests: `python tests/test_app.py`

Stack: Streamlit · SQLAlchemy · SQLite (PostgreSQL optional via `DATABASE_URL`) · Plotly · pandas.
Demo password for every user: `demo1234`.

## Version 6
- Times New Roman throughout, normal font size, no emojis. The floating card on the login page and the black card on the dashboard are kept.
- Own sidebar menu with the FINKAIZEN name at the top of every page; Settings in the sidebar holds the page zoom (default 90 %).
- "Need support? Write to us" opens a Support page that composes an e-mail to finkaizen.help@bank (mail app or Gmail). Change the address in core/config.py or with the SUPPORT_EMAIL environment variable.
- Dashboard: working search bar, Notifications, Loan journey and Next step buttons.
- Credit Bureau and Bank Data: circular progress loader. Bank selection boxes are narrower.
- Loans For You: Check Eligibility and Start Application scroll to the "Eligibility & Application Details" section; Start application moves on to Documents.
- Documents: a Terms and Conditions pop-up with a tick box appears before uploading.
