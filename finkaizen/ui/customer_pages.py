"""Customer journey screens (one function per page)."""
import time
import pandas as pd
import streamlit as st
from sqlalchemy import select
from datetime import date, datetime
from pathlib import Path
from core import models as mdl
from core.errors import HTTPException
from core.services import journey as j, queries as q
from core.services.statement_pipeline import BANKS
from . import charts
from core.services import assignment as asg, emi as emi_svc
from core.services.document_verification import DOC_TYPES
from .common import balance_panel, bank_card, dash_header, tx_list, act, db_session, dt, flash, goto, inr, kv, kpi_row, otp_boxes, banner, bar_html, flash_show, page_title, pill, run_with_loader, show_bar, show_pill, steps_html, user


def A(fn):
    """Wrap a journey function so it receives the logged-in customer's application."""
    return lambda db, *a, **k: fn(db, q.customer_app(db, user()["id"]), *a, **k)


def _timeline(steps, compact_cols=2):
    fmt = lambda at: dt(at[:16].replace("T", " ")) if at else ""
    cols = st.columns(compact_cols)
    half = (len(steps) + compact_cols - 1) // compact_cols
    for ci in range(compact_cols):
        part = steps[ci * half:(ci + 1) * half]
        if part:
            cols[ci].markdown(steps_html(part, fmt).replace('data-x', ''), unsafe_allow_html=True)


def _checks(checks):
    for c in checks:
        icon = {"pass": "✅", "warn": "⚠️", "fail": "❌"}[c["status"]]
        st.markdown(f"{icon} **{c['label']}** – {c['detail']}")


NEXT = {"ACCOUNT_CREATED": ("Verify mobile & e-mail", "Verify & Consent"), "OTP_VERIFIED": ("Give consent", "Verify & Consent"), "CONSENT_GIVEN": ("Run credit bureau check", "Credit Bureau"),
        "BUREAU_VERIFICATION": ("Run credit bureau check", "Credit Bureau"), "BUREAU_SCORECARD": ("Connect your bank", "Bank Data"), "BANK_VERIFICATION": ("Connect your bank", "Bank Data"),
        "BANKING_SCORECARD": ("Pick a loan", "Loans For You"), "PROFILE_COMPLETED": ("Pick a loan", "Loans For You"), "LOAN_SELECTED": ("Check eligibility", "Loans For You"),
        "ELIGIBILITY_CHECK": ("Upload documents", "Documents"), "DOCUMENT_UPLOAD": ("Verify documents", "Documents"), "DOCUMENT_VERIFICATION": ("Review & submit", "Review & Decision"),
        "APPLICATION_REVIEW": ("Submit application", "Review & Decision"), "FINAL_SUBMISSION": ("See your decision", "Review & Decision"), "RISK_ASSESSMENT": ("See your decision", "Review & Decision"),
        "LOAN_DECISION": ("See your decision / set up NACH", "Review & Decision → My Loan"), "NACH": ("Complete NACH", "My Loan"), "EMI": ("Track repayments", "My Loan"), "COLLECTION": ("Track repayments", "My Loan")}


# ------------------------------------------------------------------ dashboard header: search, notifications, loan journey
STEP_PAGE = {"ACCOUNT_CREATED": "verify", "OTP_VERIFIED": "verify", "CONSENT_GIVEN": "verify", "BUREAU_VERIFICATION": "credit", "BUREAU_SCORECARD": "credit",
             "BANK_VERIFICATION": "bank", "BANKING_SCORECARD": "bank", "PROFILE_COMPLETED": "loans", "LOAN_SELECTED": "loans", "ELIGIBILITY_CHECK": "loans",
             "DOCUMENT_UPLOAD": "documents", "DOCUMENT_VERIFICATION": "documents", "APPLICATION_REVIEW": "decision", "FINAL_SUBMISSION": "decision",
             "RISK_ASSESSMENT": "decision", "LOAN_DECISION": "decision", "NACH": "loan", "EMI": "loan", "COLLECTION": "loan"}
SEARCH_INDEX = [("🏠 My Journey", "journey", "dashboard home overview progress status"), ("🔐 Verify & Consent", "verify", "otp mobile email verify consent contact"),
                ("📊 Credit Bureau", "credit", "credit score bureau cibil pan risk"), ("🏦 Bank Data", "bank", "bank statement account aggregator upload transactions"),
                ("💰 Loans For You", "loans", "loan personal home car bike education business eligibility apply filter"), ("📄 Documents", "documents", "documents upload kyc aadhaar pan income proof address"),
                ("✅ Review & Decision", "decision", "decision approval approved submit review timeline emi schedule"), ("🧾 My Loan (NACH / EMI)", "loan", "nach emi repayment mandate schedule loan account")]


def _notifications(o, loan):
    items = []
    cur = next((t for t in o["timeline"] if t["state"] == "current"), None)
    if cur:
        step, where = NEXT.get(o["last_done"], NEXT["ACCOUNT_CREATED"])
        items.append(("👉", f"Next step: {step}", f"Open {where}"))
    if o["docs_required"] and o["docs_verified"] < o["docs_required"] and o["app"].product_id:
        items.append(("📄", f"{o['docs_verified']} of {o['docs_required']} required documents verified", "Documents"))
    if loan:
        pos = loan["position"]
        items.append(("🗓️", f"Next EMI {inr(pos['next_emi'])} due on {dt(pos['next_due_date'])}", "My Loan"))
    for t in reversed([t for t in o["timeline"] if t["state"] == "done" and t["at"]][-4:]):
        items.append(("✅", f"{t['label']} completed", t["at"][:16].replace("T", " ")))
    return items


def _search_box():
    qy = st.text_input("Search pages, steps or help", key="nav_search", placeholder="e.g. documents, EMI, OTP, bank").strip().lower()
    hits = [(t, k) for t, k, kw in SEARCH_INDEX if not qy or qy in t.lower() or qy in kw]
    if not hits:
        st.caption("No matching page. Try: credit, bank, loan, documents, EMI.")
    for t, k in hits:
        if st.button(t, key=f"srch_{k}", width="stretch"):
            st.session_state.pop("nav_search", None); goto(k)


@st.dialog("Your loan journey – from applying to approval", width="large")
def journey_dialog(steps, progress):
    show_bar(progress / 100, "Journey progress", 3, f"{progress}%")
    cur = next((t for t in steps if t["state"] == "current"), None)
    for t in steps:
        icon = {"done": "✅", "current": "🔵", "pending": "⚪"}[t["state"]]
        a, b = st.columns([5, 1], vertical_alignment="center")
        a.markdown(f"{icon} **{t['label']}**" + (f" · _{t['at'][:16].replace('T', ' ')}_" if t.get("at") else (" · **you are here**" if t["state"] == "current" else "")))
        if b.button("Open", key=f"jr_{t['key']}"): goto(STEP_PAGE[t["key"]])
    st.write("")
    if cur and st.button("Continue where I left off →", type="primary", key="jr_continue", width="stretch"):
        goto(STEP_PAGE[cur["key"]])


def _journey_header(title, welcome, o, loan):
    banner(); flash_show()
    notes = _notifications(o, loan)
    unread = max(len(notes) - st.session_state.get("notes_read", 0), 0)
    h1, h2, h3, h4 = st.columns([6, 1, 1, 2], vertical_alignment="center")
    h1.markdown(f'<div class="fkz-dh"><div><h1>{title}</h1><div class="w">{welcome}</div></div></div>', unsafe_allow_html=True)
    with h2.popover("🔍", help="Search pages"):
        _search_box()
    with h3.popover(f"🔔 {unread}" if unread else "🔔", help="Notifications"):
        st.markdown("**Notifications**")
        for ic, msg, sub in notes:
            st.markdown(f"{ic} {msg}" + (f"  \n<small style='color:#8A90A0'>{sub}</small>" if sub else ""), unsafe_allow_html=True)
        if not notes: st.caption("You're all caught up.")
        if unread and st.button("Mark all as read", key="notes_mark"):
            st.session_state["notes_read"] = len(notes); st.rerun()
    if h4.button("🧭 Loan journey", type="primary", width="stretch", key="btn_journey"):
        journey_dialog(o["timeline"], o["progress"])


# ------------------------------------------------------------------ 1. journey
def page_journey():
    with db_session() as db:
        app0 = q.customer_app(db, user()["id"])
        o = q.overview(db, app0)
        bank = q.banking_payload(db, app0) if o["banking"] else None
        loan = q.loan_payload(db, app0)
    c, a = o["customer"], o["app"]
    step, where = NEXT.get(o["last_done"], NEXT["ACCOUNT_CREATED"])
    _journey_header("Your Financial Dashboard", f"Welcome back, {c.full_name.split()[0]}! &nbsp;·&nbsp; Customer ID <b>{c.customer_id}</b> &nbsp;·&nbsp; Application ID <b>{a.application_id}</b>", o, loan)
    # ---- row 1: balance, card, repayment / progress gauge
    c1, c2, c3 = st.columns([1, 1, 1], gap="medium")
    if loan:
        pos, ln = loan["position"], loan["loan"]
        c1.markdown(balance_panel("Loan balance", inr(pos["outstanding_principal"]), "Outstanding principal · Indian Rupee", f"{pos['paid_count']} EMIs paid · next {dt(pos['next_due_date'])}", f"Next step: {step}", where), unsafe_allow_html=True)
        paid = sum(r["amount"] for r in loan["repayments"] if r["status"] == "SUCCESS")
        gauge = (paid, ln.emi * ln.tenure, "Repayment summary", "Repaid")
    else:
        amt = a.requested_amount or 0
        c1.markdown(balance_panel("Requested loan", inr(amt) if amt else "—", "Indian Rupee", f"Application {o['progress']}% complete", f"Next step: {step}", where), unsafe_allow_html=True)
        gauge = (o["progress"], 100, "Application progress", "Complete %")
    c2.markdown(bank_card(a.application_id.replace("FKZ-APP-", "").replace("-", " "), c.full_name.upper(), c.customer_id.replace("FKZ-CUST-", "#"), inr(a.requested_amount) if a.requested_amount else "—", a.status), unsafe_allow_html=True)
    with c3: charts.arc_gauge(gauge[0], gauge[1], gauge[2], gauge[3], 250)
    st.write("")
    # ---- row 2: budget overview + recent transactions
    c1, c2 = st.columns([3, 2], gap="medium")
    with c1:
        if bank and bank["transactions"]:
            by = {}
            for t in bank["transactions"]:
                k = t["transaction_date"][:7]
                d_ = by.setdefault(k, [0, 0])
                d_[0 if t["transaction_type"] == "CREDIT" else 1] += t["amount"]
            ks = sorted(by)[-8:]
            charts.budget_bars([datetime.strptime(k, "%Y-%m").strftime("%b") for k in ks], [round(by[k][0]) for k in ks], [round(by[k][1]) for k in ks], "Budget overview (from your bank statement)", 330)
        else:
            st.markdown('<div class="fkz-panel"><div class="ph">Budget overview</div><div style="color:#8A90A0;font-size:13px;padding:40px 0;text-align:center">Connect your bank in <b>Bank Data</b> to see income vs expenses here.</div></div>', unsafe_allow_html=True)
    with c2:
        items = []
        if loan:
            for r in loan["repayments"][:4]:
                items.append(("🏦", "#E1ECFF", f"EMI #{r['emi_id']} · NACH", r["reference"] or "", f"-{inr(r['amount'])}", dt(r["paid_on"]), "neg" if r["status"] == "SUCCESS" else ""))
        elif bank:
            ico = {"SALARY": ("💼", "#DDF5EA"), "EMI": ("🏦", "#E1ECFF"), "RENT": ("🏠", "#FDEFD6")}
            for t in reversed(bank["transactions"][-12:]):
                if len(items) == 4: break
                e = ico.get(t["category"], ("🛒", "#ECEEF3")); cr = t["transaction_type"] == "CREDIT"
                items.append((e[0], e[1], (t["merchant"] or t["description"])[:26], t["category"].title(), ("+" if cr else "-") + inr(t["amount"]), dt(t["transaction_date"]), "pos" if cr else "neg"))
        if not items:
            items = [("📝", "#ECEEF3", "No transactions yet", "Complete the next step to get started", "", "", "")]
        st.markdown(tx_list(items, "Recent transactions", "EMIs" if loan else "From bank statement"), unsafe_allow_html=True)
    st.write("")
    kpi_row([("Credit score", o["credit"].bureau_score if o["credit"] else "—", f"Risk {o['credit'].risk_category}" if o["credit"] else "pending", "📊", "grad"),
             ("Banking score", f"{o['banking'].score:.0f}/100" if o["banking"] else "—", o["banking"].financial_health if o["banking"] else "pending", "🏦", ""),
             ("Eligibility", o["eligibility"].status.replace("_", " ").title() if o["eligibility"] else "—", "policy check", "🎯", ""),
             ("Documents verified", f"{o['docs_verified']}/{o['docs_required']}", "required docs", "📄", "peach")])
    st.write("")
    left, right = st.columns([2, 1], gap="medium")
    with left:
        st.subheader("Application status"); _timeline(o["timeline"])
    with right:
        st.subheader("Application")
        st.markdown(f"Status {pill(a.status)}<br>Mobile {pill('✓ Verified' if c.mobile_verified else 'Pending', 'green' if c.mobile_verified else 'amber')}<br>"
                    f"Email {pill('✓ Verified' if c.email_verified else 'Pending', 'green' if c.email_verified else 'amber')}", unsafe_allow_html=True)
        st.write(f"Loan: **{inr(a.requested_amount)}** · {a.requested_tenure or '—'} months · {a.purpose or '—'}")


# ------------------------------------------------------------------ 2. OTP + consent
@st.fragment(run_every=1)
def _timer(key):
    rem = int(st.session_state.get(key, 0) - time.time())
    st.caption(f"⏱ OTP valid for {rem // 60}:{rem % 60:02d}" if rem > 0 else "OTP expired – press Resend OTP")


def _otp_box(channel, cust):
    label, masked = ("Mobile Number", j.mask_mobile(cust.mobile)) if channel == "MOBILE" else ("Email", j.mask_email(cust.email))
    verified = cust.mobile_verified if channel == "MOBILE" else cust.email_verified
    with st.container(border=True):
        st.markdown(f"**{label}**  `[{masked}]`  " + pill("✓ Verified" if verified else "Not verified", "green" if verified else "amber"), unsafe_allow_html=True)
        if verified:
            st.success(f"{label.split()[0]} ✓ Verified"); return
        sent_key, exp_key = f"otp_sent_{channel}", f"otp_exp_{channel}"
        c1, c2 = st.columns(2)
        if c1.button("Verify Mobile" if channel == "MOBILE" else "Verify Email", key=f"send_{channel}", type="primary") or \
           (st.session_state.get(sent_key) and c2.button("Resend OTP", key=f"resend_{channel}")):
            ok, res = act(A(j.send_otp), channel, rerun=False)
            if ok:
                st.session_state[sent_key], st.session_state[exp_key] = res, time.time() + 300
                st.rerun()
        if st.session_state.get(sent_key):
            info = st.session_state[sent_key]
            kind = "SMS" if channel == "MOBILE" else "E-MAIL"
            st.markdown(f'<div class="fkz-sms"><div class="ic">{"💬" if channel == "MOBILE" else "✉️"}</div><div><div class="t">{kind} · FINKAIZEN · just now</div>'
                        f'<div class="m">{info["demo_otp"]} is your Finkaizen verification code. Valid for 5 minutes.</div></div></div>', unsafe_allow_html=True)
            st.markdown(otp_boxes(info["demo_otp"]), unsafe_allow_html=True)
            st.caption("✨ OTP auto-detected & auto-filled (demo only – no real SMS or e-mail is sent).")
            key = f"otp_{channel}"
            if key not in st.session_state or st.session_state.get(f"{key}_for") != info["demo_otp"]:
                st.session_state[key] = info["demo_otp"]; st.session_state[f"{key}_for"] = info["demo_otp"]
            otp = st.text_input("6-digit OTP (auto-filled)", max_chars=6, key=key)
            _timer(exp_key)
            if st.button("Verify OTP", key=f"submit_{channel}", type="primary"):
                ok, _ = act(A(j.verify_otp), channel, otp, rerun=False)
                if ok:
                    for kk in (sent_key, key, f"{key}_for"): st.session_state.pop(kk, None)
                    st.rerun()


def page_verify():
    page_title("Verification & Consent", "Step 1: verify contact details · Step 2: authorise data checks")
    with db_session() as db:
        app = q.customer_app(db, user()["id"]); cust = app.customer; doc = q.consent_doc(db, app)
    c1, c2 = st.columns(2)
    with c1: _otp_box("MOBILE", cust)
    with c2: _otp_box("EMAIL", cust)
    with st.expander("Change Contact Details"):
        nm = st.text_input("New mobile (optional)", max_chars=10); ne = st.text_input("New e-mail (optional)")
        if st.button("Save contact details"):
            act(A(j.change_contact), nm or None, ne or None, ok="Contact updated – please verify again.")
    st.divider()
    with st.container(border=True):
        st.markdown(f"<small style='color:#2B3140;letter-spacing:2px;font-weight:600'>FINKAIZEN</small>", unsafe_allow_html=True)
        st.subheader(doc["title"])
        kv([("Customer Name", doc["customer_name"]), ("Application ID", doc["application_id"]), ("Purpose", doc["purpose"])], 3)
        st.markdown("**Information Requested**"); st.markdown("\n".join(f"- ✅ {s}" for s in doc["scopes"]))
        if doc["given"]:
            st.success(f"Consent given · {dt(doc['given'].consent_timestamp, '%d %b %Y %H:%M')} · version {doc['given'].consent_version}")
        else:
            both = cust.mobile_verified and cust.email_verified
            agree = st.checkbox(doc["statement"], disabled=not both)
            if not both: st.caption("Verify both mobile and e-mail OTP to unlock consent.")
            if st.button("I Agree & Give Consent", type="primary", disabled=not (agree and both)):
                act(A(j.give_consent), ok="Consent recorded. Fetch your credit report below.", go="credit")


# ------------------------------------------------------------------ 3. bureau
def render_bureau(b, s):
    c1, c2 = st.columns([2, 3])
    with c1, st.container(border=True):
        st.markdown(f"**Bureau scorecard** · model `{s.model_name}` (swappable)")
        a, bcol = st.columns(2); a.metric("Credit Score", b.credit_score); bcol.metric("Risk Score", f"{s.risk_score:.0f} / 100")
        st.markdown("Risk category " + pill(s.risk_category), unsafe_allow_html=True)
        for n_, (k, v) in enumerate(s.breakdown.items()): show_bar(min(v / 35, 1.0), k, n_, f"+{v} risk pts")
    with c2, st.container(border=True):
        st.markdown("**Bureau report** (simulated)")
        kv([("Credit Score", b.credit_score), ("Active Loans", b.active_loans), ("Total Outstanding", inr(b.total_outstanding)), ("Repayment History", f"{b.repayment_history_pct}%"),
            ("DPD", b.dpd), ("Credit Utilization", f"{b.credit_utilization_pct}%"), ("Recent Enquiries", b.recent_enquiries), ("Overdue Amount", inr(b.overdue_amount)),
            ("Write-offs", b.write_offs), ("Settlements", b.settlements), ("Credit History", f"{b.credit_history_years} yrs"), ("Monthly obligations", inr(b.monthly_obligation))], 3)


def page_credit():
    page_title("Credit Bureau Verification", "PAN + DOB go to the dummy bureau API; the response is stored against your Application ID.")
    with db_session() as db:
        app = q.customer_app(db, user()["id"])
        b, s_ = j.latest(db, mdl.BureauReport, app.application_id), j.latest(db, mdl.CreditScore, app.application_id)
    if not b:
        st.info("We fetch your credit report using the PAN and date of birth you registered with. This needs your consent.")
        if st.button("Fetch my credit report", type="primary"):
            steps = ["Validating your PAN and date of birth", "Contacting the credit bureau", "Fetching your credit report", "Analysing repayment history", "Calculating your risk scorecard"]
            def work():
                with db_session() as db:
                    return A(j.run_bureau)(db)
            try:
                run_with_loader("Fetching your credit data…", steps, work, sub="Securely contacting the credit bureau – your data is encrypted", done_text="Credit report ready!")
            except HTTPException as e:
                st.error(e.detail); return
            flash("Credit Bureau Verification Completed Successfully – Customer bureau information is now available.")
            st.rerun()
        return
    st.success("**Credit Bureau Verification Completed Successfully** – Customer bureau information is now available.")
    render_bureau(b, s_)
    st.write("")
    c1, c2 = st.columns([3, 1])
    c1.markdown('<div class="fkz-ok">✅ Credit check done. Next step: share your <b>bank data</b> so we can score your cash-flow.</div>', unsafe_allow_html=True)
    if c2.button("Continue to Bank Data →", type="primary", key="to_bank", width="stretch"):
        goto("bank")


# ------------------------------------------------------------------ 4. bank
def render_banking(score, txns, account=None, statement=None, show_txns=True):
    m = score.metrics
    c1, c2 = st.columns([1, 2])
    with c1, st.container(border=True):
        st.metric("Banking Score", f"{score.score:.0f} / 100")
        st.markdown("Financial health " + pill(score.financial_health) + " Risk " + pill(score.banking_risk), unsafe_allow_html=True)
        if account and statement:
            st.caption(f"Source: {account.source.replace('_', ' ')} · {account.bank_name} · {statement.transaction_count} txns · {dt(statement.period_from)} → {dt(statement.period_to)}")
    with c2, st.container(border=True):
        mx = {"Salary consistency": 20, "Expense-to-income": 20, "Balance adequacy": 15, "Bounces": 15, "EMI burden": 15}
        for n_, (k, v) in enumerate(score.breakdown.items()): show_bar(min(v / mx.get(k, 5), 1.0), k, n_, f"{v}/{mx.get(k, 5)}")
    with st.expander("Key metrics", expanded=True):
        kv([("Monthly income", inr(m["monthly_income"])), ("Salary credits", f"{m['salary_credit_count']} of {m['months']} months"), ("Salary consistency (CV)", m["salary_cv"]),
            ("Total credits", inr(m["total_credits"])), ("Total debits", inr(m["total_debits"])), ("Avg / Min / Max balance", f"{inr(m['avg_balance'])} / {inr(m['min_balance'])} / {inr(m['max_balance'])}"),
            ("Cheque bounces", m["cheque_bounces"]), ("Transaction bounces", m["txn_bounces"]), ("EMI payments", f"{m['emi_payments']} ({inr(m['emi_monthly'])}/mo)"),
            ("Recurring payments", m["recurring_payments"]), ("Cash deposits / withdrawals", f"{inr(m['cash_deposits'])} / {inr(m['cash_withdrawals'])}"), ("Expense-to-income", f"{m['expense_ratio'] * 100:.0f}%")], 3)
    a, b = st.columns(2)
    with a: charts.income_expense(score.monthly)
    with b: charts.balance_trend(score.monthly)
    charts.salary_emi(score.monthly)
    if show_txns and txns:
        st.markdown("**Transactions – common format** (same schema for Account Aggregator, PDF and CSV)")
        df = pd.DataFrame(txns)[["transaction_id", "transaction_date", "description", "transaction_type", "amount", "balance", "category", "merchant", "reference_number"]]
        st.dataframe(df, width="stretch", hide_index=True, height=360)


def _add_bank():
    name = st.session_state.get("nb_name", "").strip().upper()
    pref = st.session_state.get("nb_ifsc", "").strip().upper()
    if len(name) < 3:
        st.session_state["_nb_err"] = "Enter the bank name (at least 3 letters)"; return
    if not (len(pref) == 4 and pref.isalpha()):
        st.session_state["_nb_err"] = "IFSC prefix must be 4 letters, e.g. UCBA"; return
    BANKS[name] = f"{pref}0000001"
    st.session_state["bank_pick"] = name
    st.session_state["_nb_err"] = None
    st.session_state["nb_name"] = st.session_state["nb_ifsc"] = ""
    st.toast(f"{name} added")


SAMPLE_DIR = Path(__file__).resolve().parent.parent / "sample_data"
AA_LABEL, UP_LABEL = "🏦 Account Aggregator (select your bank)", "📄 Upload bank statement (PDF / CSV)"


def page_bank():
    page_title("Bank Data", "Share 6 months of statements. Both routes are normalised into one common transaction format before scoring.")
    with db_session() as db:
        app = q.customer_app(db, user()["id"])
        p = q.banking_payload(db, app)
        bureau_ok = j.has_stage(db, app.application_id, "BUREAU_SCORECARD")
    if not bureau_ok:
        st.warning("Complete the Credit Bureau step first.")
        if st.button("Go to Credit Bureau", type="primary"): goto("credit")
        return
    method = st.radio("How would you like to share your bank data?", [AA_LABEL, UP_LABEL], horizontal=True, key="bank_method")
    if method == AA_LABEL:
        with st.container(border=True):
            st.markdown(f"**Select your bank** · {len(BANKS)} banks supported")
            bank = st.selectbox("Bank (type to search)", list(BANKS), key="bank_pick")
            with st.expander("➕ Add more bank (not in the list?)"):
                a, b_ = st.columns([3, 1])
                a.text_input("Bank name", key="nb_name", placeholder="e.g. Jammu & Kashmir Bank")
                b_.text_input("IFSC prefix", key="nb_ifsc", max_chars=4, placeholder="JAKA")
                st.button("Add bank", on_click=_add_bank)
                if st.session_state.get("_nb_err"): st.error(st.session_state["_nb_err"])
                st.caption("Demo: the added bank is available until the app restarts.")
            st.caption(f"Selected: **{bank}** · IFSC {BANKS[bank]}")
            if st.button("Connect Bank Account", type="primary", key="aa_connect"):
                steps = [f"Connecting to {bank}", "Requesting your consent artefact", "Fetching 6 months of statements", "Normalising transactions", "Computing your banking score"]
                def work():
                    with db_session() as db:
                        return A(j.run_bank_aa)(db, bank)
                try:
                    run_with_loader(f"Connecting {bank}…", steps, work, sub="Fetching your statement through the Account Aggregator", done_text="Bank connected!")
                except HTTPException as e:
                    st.error(e.detail); return
                st.session_state["bank_view"] = True
                flash(f"{bank} account connected and analysed.")
                st.rerun()
            st.caption("Demo: the Account Aggregator is simulated; the statement profile depends on your PAN's demo scenario.")
    else:
        with st.container(border=True):
            st.markdown("**Upload your bank statement**")
            sbank = st.selectbox("This statement is from (type to search)", list(BANKS), key="stmt_bank")
            f = st.file_uploader("Bank statement (PDF or CSV, max 10 MB)", type=["pdf", "csv"], key="stmt_file")
            samples = sorted(x.name for x in SAMPLE_DIR.glob("statement_*") if x.suffix in (".pdf", ".csv"))
            sample = st.selectbox("…or try one of the sample statements", ["— none —"] + samples, key="stmt_sample") if samples else "— none —"
            name, data = (f.name, f.getvalue()) if f else ((sample, (SAMPLE_DIR / sample).read_bytes()) if sample != "— none —" else (None, None))
            if st.button("Upload & Analyse", type="primary", disabled=data is None, key="stmt_go"):
                with st.spinner("Reading and normalising statement…"):
                    ok, _ = act(A(j.upload_statement), name, data, sbank, rerun=False)
                if ok:
                    st.session_state["bank_view"] = True; flash("Statement processed and analysed."); st.rerun()
    # details appear only after the connect / upload action (or when the user asks for them)
    if p["score"] and not st.session_state.get("bank_view"):
        st.info(f"A bank account ({p['account'].bank_name}) is already connected. Connect again to refresh, or view the existing analysis.")
        if st.button("View existing bank analysis"):
            st.session_state["bank_view"] = True; st.rerun()
    if p["score"] and st.session_state.get("bank_view"):
        st.divider(); st.success("Banking verification complete.")
        render_banking(p["score"], p["transactions"], p["account"], p["statement"])
        c1, c2 = st.columns([3, 1])
        c1.markdown('<div class="fkz-ok">✅ Bank data analysed. Next: see the <b>loans available for you</b>.</div>', unsafe_allow_html=True)
        if c2.button("Continue to Loans →", type="primary", key="to_loans", width="stretch"):
            goto("loans")


# ------------------------------------------------------------------ 5. loans
LOAN_ICON = {"PERSONAL_LOAN": "👤", "HOME_LOAN": "🏠", "VEHICLE_LOAN": "🚗", "EDUCATION_LOAN": "🎓", "BUSINESS_LOAN": "💼", "CONSUMER_LOAN": "📱", "GOLD_LOAN": "🪙", "LAP": "🏢", "TWO_WHEELER": "🏍️"}
DOC_HELP = {"PAN": "Permanent Account Number card", "AADHAAR": "Aadhaar card (front & back)", "BANK_STATEMENT": "Last 6 months – shared in the Bank Data step", "INCOME_PROOF": "Latest salary slips / ITR / Form 16",
            "SALARY_SLIP": "Last 3 salary slips", "ADDRESS_PROOF": "Utility bill, rent agreement or passport", "EMPLOYMENT_PROOF": "Offer letter, appointment letter or company ID",
            "EXISTING_LOAN_DOCS": "Statements / sanction letters of loans you already hold", "OTHER": "Any supporting document"}
INCOME_RANGE_MAX = 300000
RES_ICON = {"pass": "✅ Met", "warn": "⚠️ Review", "fail": "❌ Not met"}


@st.dialog("Documents & criteria", width="large")
def docs_dialog(name, req_docs, cr):
    st.markdown(f"### {name}")
    st.markdown("**Documents you need to upload**")
    rows = "".join(f'<div class="fkz-doc"><div class="i">📄</div><div><b>{DOC_TYPES.get(d, d.title())}</b><span>{DOC_HELP.get(d, "")}</span></div></div>' for d in req_docs)
    st.markdown(rows, unsafe_allow_html=True)
    st.caption("Accepted formats: PDF, JPG, PNG · max 5 MB per file.")
    st.markdown("**Eligibility criteria**")
    kv([("Age", f"{cr.min_age} – {cr.max_age} years"), ("Min monthly income", inr(cr.min_monthly_income)), ("Employment", ", ".join(cr.employment_types)),
        ("Min credit score", cr.min_credit_score), ("Min banking score", f"{cr.min_banking_score:.0f}"), ("Max EMI burden (DTI)", f"{cr.max_dti_pct:.0f}%")], 2)


def _criteria_df(checks):
    v = lambda x: "—" if x is None else str(x)
    st.dataframe(pd.DataFrame([{"Result": RES_ICON.get(c["status"], c["status"]), "Criterion": c["label"], "Required": v(c.get("required")), "Your profile": v(c.get("actual")), "Details": c["detail"]} for c in checks]),
                 width="stretch", hide_index=True)


def _why_box(res, name):
    bad = [c for c in res["checks"] if c["status"] != "pass"]
    if res["status"] == "ELIGIBLE":
        st.markdown(f'<div class="fkz-fit">✅ <b>You are eligible for the {name}.</b> You meet every criterion.</div>', unsafe_allow_html=True); return
    cls, head = ("fkz-why", f"❌ <b>You do not fit the {name} right now.</b> Reasons:") if res["status"] == "NOT_ELIGIBLE" else ("fkz-warnbox", f"⚠️ <b>You qualify for the {name} with conditions.</b> Please note:")
    items = "".join(f"<li><b>{c['label']}</b> – {c['detail']}</li>" for c in bad) or "<li>Overall policy score is below the requirement.</li>"
    tip = f"<br>💡 Maximum amount within policy for you: <b>{inr(res['max_eligible_amount'])}</b>" if res.get("max_eligible_amount") else ""
    st.markdown(f'<div class="{cls}">{head}<ul style="margin:6px 0 0 0">{items}</ul>{tip}</div>', unsafe_allow_html=True)


@st.dialog("Eligibility criteria & application", width="large")
def apply_dialog(pid):
    with db_session() as db:
        app = q.customer_app(db, user()["id"])
        p = db.get(mdl.LoanProduct, pid)
        pname, icon, pmin, pmax, tmin, tmax, purposes = p.name, LOAN_ICON.get(p.code, "💰"), float(p.min_amount), float(p.max_amount), int(p.min_tenure), int(p.max_tenure), (p.purposes or ["Other"])
    st.subheader(f"{icon} {pname}")
    top = st.container()            # criteria + verdict are drawn at the TOP, above the inputs that drive them
    st.markdown("**Choose your loan terms**")
    c = st.columns(3)
    amt = c[0].number_input("Amount (₹)", pmin, pmax, float(min(max(500000, pmin), pmax)), step=10000.0, key=f"dlg_amt{pid}")
    ten = int(c[1].number_input("Tenure (months)", tmin, tmax, min(36, tmax), step=1, key=f"dlg_ten{pid}"))
    pur = c[2].selectbox("Purpose", purposes, key=f"dlg_pur{pid}")
    with db_session() as db:
        res = j.check_eligibility(db, q.customer_app(db, user()["id"]), pid, amt, ten, persist=False)
    with top:
        _why_box(res, pname)
        st.markdown("**Eligibility criteria for this loan**")
        _criteria_df(res["checks"])
        kv([("Offered ROI", f"{res['offered_roi']}%"), ("Estimated EMI", inr(res["estimated_emi"])), ("DTI after loan", f"{res['dti_pct']}%"), ("Max within policy", inr(res["max_eligible_amount"]))], 4)
        st.divider()
    blocked = res["status"] == "NOT_ELIGIBLE"
    b1, b2 = st.columns([2, 1])
    if b1.button("✅ Confirm & start application", type="primary", key=f"dlg_go{pid}", width="stretch", disabled=blocked,
                 help="Not eligible with these terms – try a smaller amount or a longer tenure" if blocked else None):
        ok, _ = act(A(j.select_loan), pid, amt, ten, pur, rerun=False)
        if ok:
            flash("Loan selected. Next: upload your documents.")
            goto("documents")
    if b2.button("Close", key=f"dlg_close{pid}", width="stretch"):
        st.rerun()


def _loan_card(cd, cur_pid, outside=False):
    p, pv = cd["product"], cd["preview"]
    with st.container(border=True):
        st.markdown(f"### {LOAN_ICON.get(p.code, '💰')} {p.name} " + pill(pv["status"]) + (pill("Selected", "blue") if cur_pid == p.id else ""), unsafe_allow_html=True)
        st.caption(p.description)
        if outside:
            st.markdown('<div class="fkz-warnbox">🔎 <b>Not in your search results because:</b><ul style="margin:4px 0 0 0">' + "".join(f"<li>{r}</li>" for r in cd["filter_reasons"]) + "</ul></div>", unsafe_allow_html=True)
        kv([("Amount", f"{inr(p.min_amount)} – {inr(p.max_amount)}"), ("ROI for you", f"{pv['offered_roi']}%  ({p.roi_min}–{p.roi_max}%)"),
            ("Tenure", f"{p.min_tenure}–{p.max_tenure} Months"), ("Estimated EMI", f"{inr(pv['estimated_emi'])} (on {inr(pv['requested_amount'])} / {pv['requested_tenure']}m)")])
        _why_box(pv, p.name)
        b1, b2, b3 = st.columns(3)
        if b1.button("Eligibility criteria", key=f"el{p.id}", width="stretch"): apply_dialog(p.id)
        if b2.button("View Documents", key=f"vd{p.id}", width="stretch"): docs_dialog(p.name, cd["criteria"].required_documents, cd["criteria"])
        if b3.button("Start Application", key=f"sa{p.id}", type="primary", width="stretch"): apply_dialog(p.id)


def page_loans():
    page_title("Loans Available For You", "Every loan we offer is listed below with your eligibility. Use the filters to narrow the list – loans that don't match are shown separately with the reason.")
    with db_session() as db:
        app = q.customer_app(db, user()["id"])
        try:
            j.need(db, app, "BANKING_SCORECARD", "Complete the Credit Bureau and Bank Data steps first to see loans available for you.")
        except Exception as e:
            st.warning(getattr(e, "detail", str(e))); return
        all_products = db.scalars(select(mdl.LoanProduct).where(mdl.LoanProduct.is_active == True).order_by(mdl.LoanProduct.id)).all()  # noqa: E712
        purposes = sorted({x for pr in all_products for x in (pr.purposes or [])})
        names = [pr.name for pr in all_products]
        dflt = dict(type="All loans", amount=0, purpose="Any", tenure=0, inc=(0, INCOME_RANGE_MAX), emp="Any", roi=0.0)
        f = st.session_state.setdefault("loan_filters", dict(dflt))
        with st.expander("🔎 Filters (optional) – press Search to apply", expanded=False):
            with st.form("loan_filter_form"):
                r1 = st.columns(4)
                tl = ["All loans"] + names; pl = ["Any"] + purposes
                ltype = r1[0].selectbox("Loan type", tl, index=tl.index(f["type"]) if f["type"] in tl else 0)
                amount = r1[1].number_input("Loan amount (₹)", 0, step=10000, value=int(f["amount"]))
                purpose = r1[2].selectbox("Purpose", pl, index=pl.index(f["purpose"]) if f["purpose"] in pl else 0)
                tenure = r1[3].number_input("Tenure (months)", 0, step=6, value=int(f["tenure"]))
                inc = st.slider("Monthly income range (₹) – shows loans whose minimum-income requirement falls in this range", 0, INCOME_RANGE_MAX, tuple(f["inc"]), step=5000)
                r2 = st.columns(2)
                el_ = ["Any", "Salaried", "Self-Employed", "Business Owner"]
                emp = r2[0].selectbox("Employment", el_, index=el_.index(f["emp"]) if f["emp"] in el_ else 0)
                roi = r2[1].number_input("Max interest %", 0.0, step=0.5, value=float(f["roi"]))
                b1, b2 = st.columns(2)
                go_ = b1.form_submit_button("🔍 Search / Apply filters", type="primary", width="stretch")
                rst = b2.form_submit_button("Reset (show all loans)", width="stretch")
            if go_:
                st.session_state["loan_filters"] = f = dict(type=ltype, amount=amount, purpose=purpose, tenure=tenure, inc=inc, emp=emp, roi=roi)
            if rst:
                st.session_state["loan_filters"] = f = dict(dflt)
        cards = q.loans_catalog(db, app, amount=f["amount"] or None, purpose=None if f["purpose"] == "Any" else f["purpose"], tenure=f["tenure"] or None,
                                income_range=None if tuple(f["inc"]) == (0, INCOME_RANGE_MAX) else tuple(f["inc"]), employment=None if f["emp"] == "Any" else f["emp"],
                                max_roi=f["roi"] or None, loan_type=None if f["type"] == "All loans" else f["type"])
        cur_pid = app.product_id
    matched = [c for c in cards if not c["filter_reasons"]]
    outside = [c for c in cards if c["filter_reasons"]]
    st.markdown(f"**{len(matched)} of {len(cards)} loans match your search**" + ("" if outside else " – showing all available loans"))
    if not matched:
        st.info("None of the loans match these filters. See the reasons below, or press **Reset** to show all loans.")
    cols = st.columns(2)
    for i, cd in enumerate(matched):
        with cols[i % 2]:
            _loan_card(cd, cur_pid)
    if outside:
        st.markdown("### Other loans – not matching your search")
        cols = st.columns(2)
        for i, cd in enumerate(outside):
            with cols[i % 2]:
                _loan_card(cd, cur_pid, outside=True)


# ------------------------------------------------------------------ 6. documents
CHECKS = [("name_match", "Name match"), ("dob_match", "DOB match"), ("document_number_valid", "Document number"), ("validity_ok", "Validity"), ("readable", "Readability"), ("duplicate", "Duplicate")]


ALLOWED_EXT = ("pdf", "png", "jpg", "jpeg")
MAX_MB = 5


def _doc_upload(db, app, doc_type, name, data):
    d = j.upload_document(db, app, doc_type, name, data)
    ver = j.verify_document(db, d)
    return {"result": ver.result, "remarks": ver.remarks}


def page_documents():
    page_title("Documents", "Upload clear PDF / JPG / PNG files (max 5 MB each). Verification is simulated – try file names containing blur, expired, mismatch or dup to see a rejection.")
    with db_session() as db:
        app = q.customer_app(db, user()["id"]); docs = j.documents_view(db, app); has_loan = bool(app.product_id)
    if not has_loan:
        st.warning("Select a loan first (Loans For You) so we know which documents are required.")
        if st.button("Go to Loans For You", type="primary"): goto("loans")
        return
    req = [d for d in docs if d["required"]]
    done_n = sum(d["status"] == "VERIFIED" for d in req)
    show_bar(done_n / max(len(req), 1), f"{done_n} of {len(req)} required documents verified", 3, f"{int(done_n / max(len(req), 1) * 100)}%")
    shown = [d for d in docs if d["required"] or d["status"] not in ("NOT_UPLOADED", "MISSING")]
    for d in shown:
        with st.container(border=True):
            c1, c2, c3 = st.columns([3, 2, 3])
            c1.markdown(f"**{d['label']}** " + (pill("Required", "blue") if d["required"] else pill("Optional")), unsafe_allow_html=True)
            c1.caption(DOC_HELP.get(d["doc_type"], ""))
            if d["file_name"]: c1.caption(f"📎 {d['file_name']}")
            status = {"VERIFIED": "✓ Uploaded · ✓ Verified", "REJECTED": "✕ Rejected", "PROCESSING": "✓ Uploaded · ⏳ Processing", "UPLOADED": "✓ Uploaded · ⏳ Processing", "MISSING": "✕ Missing"}.get(d["status"], "Optional")
            c2.markdown(pill(status, {"VERIFIED": "green", "REJECTED": "red", "MISSING": "red"}.get(d["status"], "blue" if "Processing" in status else "slate")), unsafe_allow_html=True)
            if d["doc_type"] == "BANK_STATEMENT":
                c3.caption("Provided in the **Bank Data** step" + (" ✓" if d["status"] == "VERIFIED" else ""))
            else:
                f = c3.file_uploader("Upload", key=f"up_{d['doc_type']}", type=list(ALLOWED_EXT), label_visibility="collapsed",
                                     help=f"PDF, JPG or PNG · max {MAX_MB} MB")
                if f is not None and st.session_state.get(f"done_{d['doc_type']}") != (f.name, f.size):
                    st.session_state[f"done_{d['doc_type']}"] = (f.name, f.size)
                    if f.size == 0 or f.size > MAX_MB * 1024 * 1024:
                        c3.error(f"File must be non-empty and under {MAX_MB} MB")
                    else:
                        ok, res = act(A(_doc_upload), d["doc_type"], f.name, f.getvalue(), rerun=False)
                        if ok:
                            if res["result"] == "VERIFIED": flash(f"✅ {d['label']} accepted and verified.")
                            else: flash(f"❌ {d['label']} was rejected: {res['remarks']} – please upload a clear, valid copy.", "error")
                            st.rerun()
            if d["checks"]:
                with st.expander("Verification checks"):
                    cs = st.columns(3)
                    for i, (k, l) in enumerate(CHECKS):
                        okc = (not d["checks"][k]) if k == "duplicate" else d["checks"][k]
                        cs[i % 3].markdown(("✅ " if okc else "❌ ") + l)
                    st.caption(d["remarks"])
    missing = [d["label"] for d in req if d["status"] == "MISSING"]
    pending = [d["label"] for d in req if d["status"] in ("UPLOADED", "PROCESSING")]
    rejected = [d["label"] for d in docs if d["status"] == "REJECTED"]
    st.write("")
    if missing: st.info("Still to upload: " + ", ".join(missing))
    if rejected: st.warning("Rejected: " + ", ".join(rejected) + ". Re-upload a valid copy – or continue and the case goes to manual review.")
    c1, c2 = st.columns([3, 1])
    if not (missing or pending): c1.markdown('<div class="fkz-ok">✅ All required documents are uploaded. Continue to review and submit your application.</div>', unsafe_allow_html=True)
    if c2.button("Continue →", type="primary", disabled=bool(missing or pending), key="docs_continue", width="stretch"):
        goto("decision")


# ------------------------------------------------------------------ 7. decision
def render_decision(d, app_id):
    dec, ok, rev = d["decision"], d["decision"].decision == "APPROVED", d["decision"].decision == "MANUAL_REVIEW"
    color = "linear-gradient(125deg,#0F5C45,#1FA971)" if ok else "linear-gradient(125deg,#B7791F,#F0A93A)" if rev else "linear-gradient(125deg,#E5586E,#B3243F)"
    st.markdown(f'<div class="fkz-decision" style="background:{color}"><small style="letter-spacing:2px;opacity:.8">LOAN DECISION</small><h1 style="color:#fff;margin:0">{dec.decision.replace("_", " ")}</h1></div>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        kv([("Application ID", app_id), ("Risk", pill(dec.risk_category)), ("Product", d["product"].name)], 1)
        if ok:
            s = d["summary"]
            kv([("Approved Amount", inr(dec.approved_amount)), ("ROI", f"{dec.roi}%"), ("Tenure", f"{dec.tenure} Months"), ("EMI", inr(dec.emi)), ("Processing fee", inr(s["processing_fee"])),
                ("Total interest", inr(s["total_interest"])), ("Total repayment", inr(s["total_repayment"]))], 2)
        if dec.remarks: st.write(f"Underwriter remarks: {dec.remarks}")
    with c2:
        st.markdown("**Reason**" if ok else "**Reasons**")
        for r in dec.reasons: st.markdown(("✅ " if ok else "⚠️ " if rev else "❌ ") + r)
        if rev: st.info("A credit officer will review your case. No action is needed unless they ask for more documents.")


@st.dialog("Application timeline", width="large")
def timeline_dialog(steps):
    _timeline(steps)


@st.dialog("EMI schedule", width="large")
def emi_dialog(prod_name, amount, tenure, roi, fee_pct):
    t = date.today()
    first_due = emi_svc.add_months(t.replace(day=5), 1 if t.day <= 20 else 2)
    summ = emi_svc.loan_summary(amount, roi, tenure, fee_pct)
    rows_ = emi_svc.amortization(summ["principal"], summ["roi"], summ["tenure"], first_due)
    st.caption(f"Calculated from your {prod_name} – eligibility & application: amount, tenure and rate of interest.")
    kv([("Loan amount", inr(summ["principal"])), ("Tenure", f"{summ['tenure']} months"), ("Rate of interest", f"{summ['roi']}% p.a."), ("Monthly EMI", inr(summ["emi"])),
        ("Total interest", inr(summ["total_interest"])), ("Total repayment", inr(summ["total_repayment"]))], 3)
    df_ = pd.DataFrame(rows_)
    st.area_chart(df_.set_index("installment_no")[["principal_component", "interest_component"]].rename(columns={"principal_component": "Principal", "interest_component": "Interest"}), height=220)
    out = df_[["installment_no", "due_date", "opening_principal", "principal_component", "interest_component", "emi_amount", "closing_principal"]].copy()
    out.columns = ["#", "Due date", "Opening principal", "Principal", "Interest", "EMI", "Closing principal"]
    st.dataframe(out, width="stretch", hide_index=True, height=360)
    st.caption("Formula: EMI = P × r × (1+r)ⁿ / ((1+r)ⁿ − 1), r = annual rate / 12 / 100. First EMI is due on the 5th of the next billing month.")


def _scrutiny(officers):
    """Short 'under scrutiny' animation shown right after submission."""
    cr = next((o for o in officers if o["role"] == "CREDIT_RISK"), None)
    who = f"{cr['name']} ({cr['role_label']})" if cr else "the Credit Risk team"
    with st.status("Your application is under scrutiny by the Loan Department…", expanded=True) as status:
        for msg in ("📥 Application received by Loan Operations", f"👤 Work assigned to {who}", "🔎 Verifying KYC and uploaded documents",
                    "📊 Reviewing credit bureau and banking scorecards", "⚖️ Running risk and policy checks", "📝 Recording the decision"):
            st.write(msg); time.sleep(0.7)
        status.update(label="Scrutiny complete", state="complete", expanded=False)


def _officer_panel(officers, decided_by, decision):
    st.markdown("#### 👥 Who is handling your application")
    for o in officers:
        st.markdown(f'<div class="fkz-off"><b>{o["name"]}</b> · {o["role_label"]}<br><span>{o["task"]} · assigned {dt(o["at"], "%d %b %Y, %H:%M")} · {o["email"]}</span></div>', unsafe_allow_html=True)
    if decision.decision == "MANUAL_REVIEW":
        st.markdown(f'<div class="fkz-off"><b>Decision pending</b><br><span>Under scrutiny – awaiting the officer\'s approval.</span></div>', unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="fkz-off"><b>Decision recorded by</b> {decided_by}<br><span>{dt(decision.created_at, "%d %b %Y, %H:%M") if hasattr(decision, "created_at") else ""}</span></div>', unsafe_allow_html=True)


def page_decision():
    page_title("Review & Decision", "Final output of the Risk + Product + Finance decision engine.")
    with db_session() as db:
        app = q.customer_app(db, user()["id"]); d = q.decision_payload(db, app); aid = app.application_id; o = q.overview(db, app)
        try: rev = j.review_summary(db, app) if not d else None; rev_err = None
        except Exception as e: rev, rev_err = None, getattr(e, "detail", str(e))
        officers = asg.ensure_assignments(db, app, d["decision"]) if d else []
        decided_by = asg.decided_by_name(db, d["decision"]) if d else ""
        elig = j.latest(db, mdl.LoanEligibility, aid)
    if d:
        if st.session_state.pop("scrutiny", None) == aid:
            _scrutiny(officers)
        render_decision(d, aid)
        dec, prod = d["decision"], d["product"]
        approved = dec.decision == "APPROVED"
        if approved:
            if d["loan"]: st.success(f"Offer accepted – loan account {d['loan'].loan_account_number}. Continue in **My Loan** to complete NACH.")
            elif st.button("Accept offer", type="primary"): act(A(j.accept_offer), ok="Offer accepted. Set up your NACH mandate in My Loan.")
        st.write("")
        _officer_panel(officers, decided_by, dec)
        st.write("")
        b1, b2, b3 = st.columns(3)
        if b1.button("🕒 Application timeline", width="stretch", key="btn_tl"): timeline_dialog(o["timeline"])
        if b2.button("🏠 Go to Dashboard", width="stretch", key="btn_dash"): goto("journey")
        if b3.button("📅 EMI schedule", width="stretch", key="btn_emi", disabled=not approved, help=None if approved else "Available once the loan is approved"):
            emi_dialog(prod.name, dec.approved_amount, dec.tenure, dec.roi, prod.processing_fee_pct)
        if not approved: st.caption("EMI schedule is available when the loan is approved.")
        return
    if rev_err:
        st.warning(rev_err + " – complete the earlier steps first."); return
    with st.container(border=True):
        st.subheader("Application summary")
        kv([("Product", rev["product"]), ("Amount", inr(rev["amount"])), ("Tenure", f"{rev['tenure']} months"), ("Purpose", rev["purpose"]), ("Eligibility", pill(rev["eligibility_status"])),
            ("Estimated EMI @ ROI", f"{inr(rev['estimated_emi'])} @ {rev['roi']}%")], 3)
        if rev["missing"]: st.error("Missing: " + ", ".join(rev["missing"]))
        if rev["pending"]: st.info("Awaiting verification: " + ", ".join(rev["pending"]))
        if rev["rejected"]: st.warning("Rejected documents: " + ", ".join(rev["rejected"]) + " – re-upload, or submit and the case goes to manual review.")
        if rev["ready_to_submit"]: st.success("All documents verified. Ready to submit.")
        if st.button("Final submission", type="primary", disabled=bool(rev["missing"] or rev["pending"])):
            ok, _ = act(A(j.submit_application), rerun=False)
            if ok:
                with db_session() as db:
                    ap = q.customer_app(db, user()["id"])
                    asg.ensure_assignments(db, ap)
                st.session_state["scrutiny"] = aid
                flash("Application submitted – it is now with the Loan Department.")
                st.rerun()


# ------------------------------------------------------------------ 8. loan / NACH / EMI
def render_schedule(rows_):
    df = pd.DataFrame(rows_)[["installment_no", "due_date", "opening_principal", "principal_component", "interest_component", "emi_amount", "closing_principal", "status"]]
    df.columns = ["#", "Due date", "Opening principal", "Principal", "Interest", "EMI", "Closing principal", "Status"]
    st.dataframe(df, width="stretch", hide_index=True)


def page_loan():
    page_title("NACH & EMI", "Set up → register → verify → EMI schedule")
    with db_session() as db:
        app = q.customer_app(db, user()["id"]); p = q.loan_payload(db, app)
    if not p:
        st.info("No loan yet. Once your application is approved and you accept the offer, NACH and EMI details appear here."); return
    ln, pos, m = p["loan"], p["position"], p["mandate"]
    st.caption(f"Loan account **{ln.loan_account_number}** · " + "")
    k = st.columns(4)
    k[0].metric("Loan amount", inr(ln.principal), f"{ln.roi}% · {ln.tenure} months", delta_color="off", delta_arrow="off"); k[1].metric("EMI", inr(ln.emi))
    k[2].metric("Outstanding principal", inr(pos["outstanding_principal"])); k[3].metric("Payment status", pos["payment_status"].replace("_", " "), f"{pos['dpd']} DPD" if pos["dpd"] else None, delta_color="inverse")
    with st.container(border=True):
        st.subheader("NACH mandate")
        if not m:
            st.write("Register an auto-debit mandate on your linked bank account to start EMI collection.")
            if st.button("Set up NACH", type="primary"): act(A(j.setup_nach), ok="Mandate registered and submitted to the bank.")
        else:
            steps = ["Pending", "Submitted", "Active"]; idx = {"PENDING": 0, "SUBMITTED": 1, "ACTIVE": 2}.get(m.status, -1)
            sc = st.columns(4)
            for i, s in enumerate(["1. Mandate registration", "2. Submitted to bank", "3. Mandate verified"]): sc[i].markdown(pill(s, "green" if idx >= i else "slate"), unsafe_allow_html=True)
            sc[3].markdown(pill("Failed / Cancelled", "red" if m.status in ("FAILED", "CANCELLED") else "slate"), unsafe_allow_html=True)
            kv([("Status", pill(m.status)), ("UMRN", m.umrn or "—"), ("Bank / Account", f"{m.bank_name} · {m.account_number_masked}"), ("Max debit", inr(m.max_amount))] + ([("Reason", m.failure_reason)] if m.failure_reason else []), 2)
            if m.status == "SUBMITTED":
                st.info("Waiting for the sponsor bank (the Bank Operations team activates it). Demo shortcut below.")
                if st.button("Simulate bank response (activate mandate)"): act(A(lambda db, app: j.nach_action(db, app, "ACTIVATE", app.customer.customer_id)), ok="Mandate is now ACTIVE.")
            if m.status in ("FAILED", "CANCELLED") and st.button("Re-register mandate"): act(A(j.setup_nach), ok="Mandate re-submitted.")
    a, b = st.columns([1, 2])
    with a, st.container(border=True):
        st.markdown("**Loan cost**")
        kv([("Principal", inr(ln.principal)), ("Total interest", inr(ln.total_interest)), ("Processing fee", inr(ln.processing_fee)), ("Total repayment", inr(ln.total_repayment)),
            ("Last payment", pos["last_payment"] or "—"), ("Next payment", pos["next_due_date"] or "—")], 1)
    with b: charts.amort(p["schedule"])
    st.markdown("**EMI schedule** – principal · interest · outstanding principal · total EMI"); render_schedule(p["schedule"])
    st.markdown("**Repayments**")
    if p["repayments"]: st.dataframe(pd.DataFrame(p["repayments"])[["paid_on", "amount", "mode", "status", "reference", "remarks"]], width="stretch", hide_index=True)
    else: st.caption("No repayments yet.")
