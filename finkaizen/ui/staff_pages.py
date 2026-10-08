"""Internal team workspaces. Every page works on the same Application IDs; what each role sees is decided by core.security.PERMISSIONS."""
import pandas as pd
import streamlit as st
from sqlalchemy import select
from core import models as mdl
from core.security import PERMISSIONS, ROLE_LABELS, ROLES, can
from core.services import emi as emi_svc, journey as j, queries as q
from core import demo_data as dd
from . import charts
from .common import balance_panel, bank_card, dash_header, tx_list, act, db_session, dt, inr, kv, kpi_row, lakh, page_title, pill, user
from .customer_pages import _checks, render_bureau, render_schedule

INTRO = {"SALES": "Onboarding & application initiation – profile, consent, documents and the funnel.", "CREDIT_RISK": "Bureau, banking scores, risk, eligibility and decisions.",
         "NACH_OPS": "Mandates, EMI schedules and bank operations.", "COLLECTION": "Repayments, bounces, DPD buckets and alerts.", "PRODUCT": "Loan products, criteria, ROI and tenure.",
         "FINANCE": "Income, exposure, pricing, disbursement and repayment totals.", "TECH": "APIs, database, authentication and audit trail."}


def page_dashboard():
    u = user()
    with db_session() as db: d = q.dashboard(db); recent = q.applications(db, u["role"], "", "")[:6]
    k = d["kpis"]
    dash_header(f"{ROLE_LABELS[u['role']]} Dashboard", f"Welcome back, {u['full_name'].split()[0]}! &nbsp;·&nbsp; {INTRO[u['role']]}", right="Portfolio view")
    c1, c2, c3 = st.columns(3, gap="medium")
    c1.markdown(balance_panel("Total disbursed", inr(k["disbursed"]), "Indian Rupee · active book", f"{k['active_loans']} active loans · {k['approved']} approved", "Live portfolio"), unsafe_allow_html=True)
    c2.markdown(bank_card("FKZ PORTFOLIO " + str(k["total"]).zfill(4), u["full_name"].upper(), ROLE_LABELS[u["role"]].upper()[:12], lakh(k["disbursed"]), "LIVE"), unsafe_allow_html=True)
    with c3: charts.arc_gauge(k["collected"], max(k["collected"] + k["overdue"], 1), "Collections summary", "Collected", 250)
    st.write("")
    c1, c2 = st.columns([3, 2], gap="medium")
    with c1: charts.budget_bars(dd.MONTHS, [x * 100000 for x in dd.COLLECTED], [x * 100000 for x in dd.DISBURSED], "Disbursement vs collection (sample data)", 330)
    with c2:
        ic = {"approved": ("", "#DDF5EA"), "mandate": ("", "#E1ECFF"), "review": ("", "#FDEFD6"), "rejected": ("", "#FDE3E4")}
        items = []
        for n, t, a in dd.ACTIVITY[:4]:
            e = ic["approved"] if "approved" in t else ic["mandate"] if "andate" in t else ic["review"] if "review" in t else ic["rejected"] if "rejected" in t else ("", "#ECEEF3")
            items.append((e[0], e[1], n, t[:36], a, "", ""))
        st.markdown(tx_list(items, "Recent activity", "Sample data"), unsafe_allow_html=True)
    st.write("")
    kpi_row([("Total applications", k["total"], "all customers", "", "grad"), ("Approved / disbursed", k["approved"], "incl. active loans", "", ""),
             ("Manual review", k["review"], "needs underwriter", "", ""), ("Rejected", k["rejected"], "policy / risk", "", "")])
    st.write("")
    kpi_row([("Avg credit score", k["avg_credit"], "bureau (simulated)", "", ""), ("Avg banking score", k["avg_bank"], "out of 100", "", ""),
             ("Disbursed", lakh(k["disbursed"]), f"{k['active_loans']} active loans", "", "peach"), ("Overdue", lakh(k["overdue"]), f"collected {lakh(k['collected'])}", "", "")])
    st.write("")
    c = st.columns(3)
    colors = {"APPROVED": charts.BRAND, "DISBURSED": charts.BRAND, "MANUAL_REVIEW": charts.AMBER, "REJECTED": charts.ROSE, "IN_PROGRESS": charts.LILAC, "SUBMITTED": charts.SKY}
    with c[0]: charts.donut([s.replace("_", " ") for s in d["status"]], list(d["status"].values()), [colors.get(s, charts.SLATE) for s in d["status"]], "Decision status")
    with c[1]: charts.bars(list(d["score_dist"]), list(d["score_dist"].values()), [charts.ROSE, charts.PEACH, charts.LILAC, charts.BRAND], "Bureau score distribution")
    with c[2]: charts.bars(list(d["buckets"]), list(d["buckets"].values()), [charts.BRAND, charts.LILAC, charts.PEACH, charts.ROSE], "Collections by DPD bucket")

    st.markdown("#### Portfolio trends  <span class='fkz-pill fkz-violet'>sample data</span>", unsafe_allow_html=True)
    c = st.columns([3, 2])
    with c[0]: charts.wave(dd.MONTHS, {"Approval rate %": dd.APPROVAL_RATE}, "Approval rate trend")
    with c[1]: charts.bars(dd.MONTHS, dd.APPLICATIONS, [charts.LILAC] * 7 + [charts.BRAND], "Applications per month")
    c = st.columns([2, 2, 3])
    with c[0]:
        rows = "".join(f'<div class="fkz-feed"><div class="av">{n[0]}</div><div><div class="n">{n}</div><div class="d">{v/1e5:.1f}L disbursed · {a} loans</div></div><div class="a">₹{v:,}</div></div>' for n, v, a in dd.CITIES[:5])
        st.markdown(f'<div style="background:#fff;border:1px solid #ECE8F8;border-radius:20px;padding:14px 18px;box-shadow:0 6px 24px rgba(76,53,176,.07)"><b style="font-size:15px">Regional report</b>{rows}</div>', unsafe_allow_html=True)
    with c[1]: charts.donut(list(dd.PRODUCT_MIX), list(dd.PRODUCT_MIX.values()), [charts.BRAND, charts.PEACH, charts.LILAC, charts.SKY, charts.AMBER, charts.SLATE], "Product mix")
    with c[2]: charts.heat(dd.HEAT, dd.HEAT_SLOTS, dd.HEAT_DAYS, "Application activity (day × time)")
    c = st.columns([3, 2, 2])
    with c[0]:
        rows = "".join(f'<div class="fkz-feed"><div class="av">{n[0]}</div><div><div class="n">{n}</div><div class="d">{t}</div></div><div class="a">{a}</div></div>' for n, t, a in dd.ACTIVITY)
        st.markdown(f'<div style="background:#fff;border:1px solid #ECE8F8;border-radius:20px;padding:14px 18px;box-shadow:0 6px 24px rgba(76,53,176,.07)"><b style="font-size:15px">Recent activity</b>{rows}</div>', unsafe_allow_html=True)
    with c[1]: charts.gauge(float(k["avg_bank"]), "Avg banking score")
    with c[2]: charts.radar(list(dd.TEAM_LOAD), list(dd.TEAM_LOAD.values()), "Team workload %")
    charts.funnel([f["stage"] for f in d["funnel"]], [f["count"] for f in d["funnel"]])
    st.subheader("Recent applications")
    if recent:
        keys = list(recent[0].keys())
        st.dataframe(pd.DataFrame(recent), width="stretch", hide_index=True)


# ------------------------------------------------------------------ applications + role-filtered detail
def page_applications():
    u = user(); page_title("Applications", "One Application ID – every team opens the same record, filtered to what its role may see.")
    c = st.columns([3, 2])
    qs = c[0].text_input("Search name / Application ID", "")
    stt = c[1].selectbox("Status", ["", "IN_PROGRESS", "MANUAL_REVIEW", "APPROVED", "REJECTED", "DISBURSED"], format_func=lambda x: x.replace("_", " ").title() or "All statuses")
    with db_session() as db: rows_ = q.applications(db, u["role"], qs, stt)
    if not rows_: st.info("No applications."); return
    st.dataframe(pd.DataFrame(rows_), width="stretch", hide_index=True)
    ids = [r["Application ID"] for r in rows_]
    default = ids.index(st.session_state["open_app"]) if st.session_state.get("open_app") in ids else 0
    sel = st.selectbox("Open application", ids, index=default, format_func=lambda i: f"{i} – {next(r['Customer'] for r in rows_ if r['Application ID'] == i)}")
    st.session_state["open_app"] = sel
    st.divider(); render_detail(sel)


def render_detail(app_id):
    u = user()
    with db_session() as db: v = q.application_view(db, app_id, u)
    h = v["header"]; S = lambda n: n in v["visible_sections"]
    st.subheader(f"{h['customer_name']}  " + "")
    st.markdown(f"`{h['application_id']}` · `{h['customer_id']}` · " + pill(h["status"]) + " " + pill(f"Viewing as {ROLE_LABELS[u['role']]}", "violet"), unsafe_allow_html=True)
    st.caption("Role-based view – sections you may see: " + " · ".join(v["visible_sections"]))
    if can(u["role"], "decision.manual") and h["status"] == "MANUAL_REVIEW":
        with st.container(border=True):
            st.warning("**Manual review required**"); [st.markdown(f"- {r}") for r in (v.get("decision") or {}).get("reasons", [])]
            remarks = st.text_input("Underwriter remarks (mandatory)", key=f"rem_{app_id}")
            c = st.columns(6)
            if c[0].button("Approve", type="primary", key=f"ap_{app_id}"): act(lambda db: j.manual_decision(db, j.get_app(db, app_id), _u(db), "APPROVED", remarks), ok="Application approved.")
            if c[1].button("Reject", key=f"rj_{app_id}"): act(lambda db: j.manual_decision(db, j.get_app(db, app_id), _u(db), "REJECTED", remarks), ok="Application rejected.")
    tabs_spec = []
    if S("profile"): tabs_spec.append(("Profile", lambda: _profile(v)))
    if S("bureau") and v.get("bureau"): tabs_spec.append(("Bureau", lambda: _bureau(v)))
    if S("banking") and v.get("banking"): tabs_spec.append(("Banking", lambda: _banking(v)))
    if S("banking_balances") and v.get("banking_balances"): tabs_spec.append(("Balances", lambda: _balances(v)))
    if S("product_selection"): tabs_spec.append(("Loan request", lambda: kv([(k.title(), v["product_selection"][k] or "—") for k in v["product_selection"]], 2)))
    if S("eligibility") and v.get("eligibility"): tabs_spec.append(("Eligibility", lambda: _elig(v)))
    if S("eligibility_summary") and v.get("eligibility_summary"): tabs_spec.append(("Eligibility", lambda: kv([(k.replace("_", " ").title(), v["eligibility_summary"][k]) for k in v["eligibility_summary"]], 2)))
    if S("risk") and v.get("risk"): tabs_spec.append(("Risk & decision", lambda: _risk(v)))
    if S("decision_summary") and v.get("decision_summary"): tabs_spec.append(("Decision", lambda: kv([(k.replace("_", " ").title(), v["decision_summary"][k]) for k in v["decision_summary"]], 2)))
    if S("finance") and v.get("finance"): tabs_spec.append(("Finance", lambda: _finance(v)))
    if S("documents"): tabs_spec.append(("Documents", lambda: _docs(v)))
    if S("consent") and v.get("consent"): tabs_spec.append(("Consent", lambda: kv([("Status", v["consent"]["consent_status"]), ("Timestamp", v["consent"]["consent_timestamp"][:19]), ("Version", v["consent"]["consent_version"])], 3)))
    if S("loan") and v.get("loan"): tabs_spec.append(("Loan & NACH", lambda: _loan(v)))
    if S("emi_schedule") and v.get("emi_schedule"): tabs_spec.append(("EMI schedule", lambda: render_schedule(v["emi_schedule"])))
    if S("repayments") and v.get("repayments") is not None and S("loan"): tabs_spec.append(("Repayments", lambda: st.dataframe(pd.DataFrame(v["repayments"]), width="stretch", hide_index=True) if v["repayments"] else st.caption("None yet")))
    if S("audit"): tabs_spec.append(("Audit trail", lambda: st.dataframe(pd.DataFrame(v["audit"])[["created_at", "actor", "action", "success"]], width="stretch", hide_index=True)))
    if S("timeline"): tabs_spec.append(("Timeline", lambda: [st.markdown(f"{t['label']} \u2013 " + {"done": "Completed", "current": "In progress", "pending": "Pending"}[t["state"]]) for t in v["timeline"]]))
    if tabs_spec:
        for tab, (_, fn) in zip(st.tabs([t for t, _ in tabs_spec]), tabs_spec):
            with tab: fn()


def _u(db):  # current staff user row
    return db.get(mdl.User, user()["id"])


def _profile(v):
    p = v["profile"]; kv([(k.replace("_", " ").title(), ("Yes" if x else "No") if isinstance(x, bool) else (inr(x) if "income" in k and not isinstance(x, str) else x)) for k, x in p.items()], 3)


def _bureau(v):
    class O: pass
    b, s = O(), O(); b.__dict__.update(v["bureau"]); s.__dict__.update(v["credit_score"]); render_bureau(b, s)


def _banking(v):
    b = v["banking"]; st.metric("Banking score", f"{b['score']:.0f}/100", f"{b['financial_health']} · risk {b['banking_risk']}", delta_color="off", delta_arrow="off")
    c = st.columns(2)
    with c[0]: charts.income_expense(b["monthly"])
    with c[1]: charts.balance_trend(b["monthly"])
    charts.salary_emi(b["monthly"])
    with st.expander("Metrics"): kv([(k.replace("_", " ").title(), x) for k, x in b["metrics"].items()], 4)


def _balances(v):
    b = v["banking_balances"]; kv([("Average", inr(b["avg_balance"])), ("Minimum", inr(b["min_balance"])), ("Maximum", inr(b["max_balance"]))], 3)
    charts.balance_trend([{**m, "min_balance": m["closing_balance"]} for m in b["monthly"]])


def _elig(v):
    e = v["eligibility"]; st.markdown(pill(e["status"]), unsafe_allow_html=True); _checks(e["checks"])
    kv([("DTI", f"{e['dti_pct']}%"), ("ROI", f"{e['offered_roi']}%"), ("Max amount", inr(e["max_eligible_amount"]))], 3)


def _risk(v):
    r = v["risk"]; st.markdown("Combined risk " + pill(r["risk_category"]), unsafe_allow_html=True)
    kv([("Bureau risk", r["bureau_risk"]), ("Banking risk", r["banking_risk"]), ("DTI risk", r["dti_risk"]), ("Combined (45/35/20)", r["combined_risk_score"])], 4)
    d = v.get("decision")
    if d:
        st.markdown("**Decision** " + pill(d["decision"]) + f" by `{d['decided_by']}`", unsafe_allow_html=True)
        for x in d["reasons"]: st.markdown(f"- {x}")
        if d.get("remarks"): st.caption("Remarks: " + d["remarks"])
        if d.get("approved_amount"): kv([("Approved", inr(d["approved_amount"])), ("ROI", f"{d['roi']}%"), ("Tenure", f"{d['tenure']}m"), ("EMI", inr(d["emi"]))], 4)


def _finance(v):
    f = v["finance"]
    kv([("Customer income (annual)", inr(f["customer_income_annual"])), ("Monthly salary (verified)", inr(f["monthly_salary"])), ("Avg bank balance", inr(f["bank_balance_avg"])), ("Loan amount", inr(f["loan_amount"])),
        ("ROI", f"{f['roi']}%"), ("Tenure", f"{f['tenure']} months"), ("Processing fee", inr(f["processing_fee"])), ("EMI", inr(f["emi"])), ("Interest amount", inr(f["total_interest"])),
        ("Total repayment", inr(f["total_repayment"]))], 3)


def _docs(v):
    for d in v["documents"]:
        if d["required"] or d["document_id"]:
            st.markdown(f"**{d['label']}** " + pill(d["status"]) + (f" – {d['remarks']}" if d.get("remarks") else ""), unsafe_allow_html=True)


def _loan(v):
    l = v["loan"]; p = l["position"]
    kv([("Loan account", l["loan_account_number"]), ("Status", pill(l["status"])), ("Principal", inr(l["principal"])), ("ROI / tenure", f"{l['roi']}% / {l['tenure']}m"), ("EMI", inr(l["emi"])),
        ("Outstanding principal", inr(p["outstanding_principal"])), ("Payment status", pill(p["payment_status"])), ("DPD", p["dpd"]), ("Overdue", inr(p["overdue_amount"]))], 3)
    if v.get("nach"): st.markdown("**NACH** " + pill(v["nach"]["status"]) + f" · UMRN `{v['nach']['umrn']}` · {v['nach']['bank_name']} {v['nach']['account_number_masked']}", unsafe_allow_html=True)


# ------------------------------------------------------------------ product
DOCS = ["PAN", "AADHAAR", "BANK_STATEMENT", "INCOME_PROOF", "SALARY_SLIP", "ADDRESS_PROOF", "EMPLOYMENT_PROOF", "EXISTING_LOAN_DOCS"]
EMP = ["Salaried", "Self-Employed", "Business Owner"]


def page_products():
    u = user(); page_title("Loan Products & Criteria", "The Product team owns these rules; the Eligibility and Decision engines read them live.")
    with db_session() as db:
        prods = [(p, p.criteria) for p in db.scalars(select(mdl.LoanProduct).order_by(mdl.LoanProduct.id))]
        view = [{"id": p.id, "name": p.name, "code": p.code, "live": p.is_active, "amt": f"{inr(p.min_amount)} – {inr(p.max_amount)}", "ten": f"{p.min_tenure}–{p.max_tenure} m", "roi": f"{p.roi_min}–{p.roi_max}%",
                 "pricing": p.risk_pricing, "fee": p.processing_fee_pct, "c": c} for p, c in prods]
    cols = st.columns(2)
    for i, p in enumerate(view):
        c = p["c"]
        with cols[i % 2], st.container(border=True):
            st.markdown(f"### {p['name']} " + pill("Live" if p["live"] else "Not launched", "green" if p["live"] else "slate"), unsafe_allow_html=True)
            kv([("Loan amount", p["amt"]), ("Tenure", p["ten"]), ("ROI", p["roi"]), ("Risk pricing", f"L {p['pricing']['LOW']}% · M {p['pricing']['MEDIUM']}% · H {p['pricing']['HIGH']}%"), ("Processing fee", f"{p['fee']}%"),
                ("Age", f"{c.min_age}–{c.max_age}"), ("Min income", inr(c.min_monthly_income)), ("Min credit score", c.min_credit_score), ("Min banking score", c.min_banking_score), ("Max DTI", f"{c.max_dti_pct}%"),
                ("Max risk", c.max_risk_category), ("Employment", ", ".join(c.employment_types))], 2)
            st.caption("Documents: " + ", ".join(d.replace("_", " ").title() for d in c.required_documents))
            if can(u["role"], "product.manage") and st.button("Edit", key=f"ed{p['id']}"): st.session_state["edit_product"] = p["id"]
    if can(u["role"], "product.manage"):
        if st.button("New product"): st.session_state["edit_product"] = 0
        pid = st.session_state.get("edit_product")
        if pid is not None: _product_form(pid, next((x for x in view if x["id"] == pid), None))


def _product_form(pid, cur):
    with db_session() as db:
        p = db.get(mdl.LoanProduct, pid) if pid else None
        base = dict(name=p.name, description=p.description, is_active=p.is_active, purposes=p.purposes, min_amount=p.min_amount, max_amount=p.max_amount, min_tenure=p.min_tenure, max_tenure=p.max_tenure,
                    roi_min=p.roi_min, roi_max=p.roi_max, risk_pricing=p.risk_pricing, processing_fee_pct=p.processing_fee_pct) if p else \
               dict(name="", description="", is_active=True, purposes=[], min_amount=50000, max_amount=1000000, min_tenure=12, max_tenure=60, roi_min=11.5, roi_max=18.0, risk_pricing={"LOW": 12.5, "MEDIUM": 15.0, "HIGH": 18.0}, processing_fee_pct=2.0)
        c0 = p.criteria if p else None
        cb = dict(min_age=c0.min_age, max_age=c0.max_age, min_monthly_income=c0.min_monthly_income, employment_types=c0.employment_types, min_credit_score=c0.min_credit_score, min_banking_score=c0.min_banking_score,
                  max_dti_pct=c0.max_dti_pct, max_risk_category=c0.max_risk_category, required_documents=c0.required_documents, review_credit_buffer=c0.review_credit_buffer) if c0 else \
             dict(min_age=21, max_age=60, min_monthly_income=25000.0, employment_types=["Salaried"], min_credit_score=700, min_banking_score=65.0, max_dti_pct=50.0, max_risk_category="MEDIUM", required_documents=["PAN", "AADHAAR", "BANK_STATEMENT"], review_credit_buffer=30)
    st.divider(); st.subheader("Edit product" if pid else "New product")
    with st.form("prod_form"):
        a = st.columns(3); name = a[0].text_input("Name", base["name"]); desc = a[1].text_input("Description", base["description"]); live = a[2].checkbox("Live (visible to customers)", base["is_active"])
        purposes = st.text_input("Purposes (comma separated)", ", ".join(base["purposes"]))
        b = st.columns(4); mina = b[0].number_input("Min amount ₹", value=float(base["min_amount"]), step=10000.0); maxa = b[1].number_input("Max amount ₹", value=float(base["max_amount"]), step=10000.0)
        mint = b[2].number_input("Min tenure (m)", value=int(base["min_tenure"]), step=1); maxt = b[3].number_input("Max tenure (m)", value=int(base["max_tenure"]), step=1)
        r = st.columns(6); roimin = r[0].number_input("ROI min %", value=float(base["roi_min"]), step=0.25); roimax = r[1].number_input("ROI max %", value=float(base["roi_max"]), step=0.25)
        rl = r[2].number_input("ROI LOW risk %", value=float(base["risk_pricing"]["LOW"]), step=0.25); rm = r[3].number_input("ROI MEDIUM %", value=float(base["risk_pricing"]["MEDIUM"]), step=0.25)
        rh = r[4].number_input("ROI HIGH %", value=float(base["risk_pricing"]["HIGH"]), step=0.25); fee = r[5].number_input("Processing fee %", value=float(base["processing_fee_pct"]), step=0.25)
        st.markdown("**Eligibility criteria & risk rules**")
        c = st.columns(5); mina_g = c[0].number_input("Min age", value=int(cb["min_age"])); maxa_g = c[1].number_input("Max age", value=int(cb["max_age"])); minc = c[2].number_input("Min monthly income ₹", value=float(cb["min_monthly_income"]), step=1000.0)
        mcs = c[3].number_input("Min credit score", value=int(cb["min_credit_score"]), step=5); mbs = c[4].number_input("Min banking score", value=float(cb["min_banking_score"]), step=1.0)
        d = st.columns(3); dti = d[0].number_input("Max DTI %", value=float(cb["max_dti_pct"]), step=1.0); mrc = d[1].selectbox("Max risk category", ["LOW", "MEDIUM", "HIGH"], index=["LOW", "MEDIUM", "HIGH"].index(cb["max_risk_category"]))
        buf = d[2].number_input("Review buffer (score pts)", value=int(cb["review_credit_buffer"]))
        emp = st.multiselect("Employment types", EMP, cb["employment_types"]); docs = st.multiselect("Required documents", DOCS, [x for x in cb["required_documents"] if x in DOCS])
        ok = st.form_submit_button("Save product", type="primary")
    if ok:
        data = dict(name=name, description=desc, is_active=live, purposes=[x.strip() for x in purposes.split(",") if x.strip()], min_amount=mina, max_amount=maxa, min_tenure=int(mint), max_tenure=int(maxt),
                    roi_min=roimin, roi_max=roimax, risk_pricing={"LOW": rl, "MEDIUM": rm, "HIGH": rh}, processing_fee_pct=fee)
        crit = dict(min_age=int(mina_g), max_age=int(maxa_g), min_monthly_income=minc, employment_types=emp, min_credit_score=int(mcs), min_banking_score=mbs, max_dti_pct=dti, max_risk_category=mrc, required_documents=docs, review_credit_buffer=int(buf))
        st.session_state.pop("edit_product", None)
        act(lambda db: q.save_product(db, user()["email"], data, crit, pid or None), ok="Product saved.")


# ------------------------------------------------------------------ NACH / finance / collection
def page_nach():
    u = user(); page_title("NACH & EMI", "Mandate registration to verification to EMI schedule. Statuses: Pending · Submitted · Active · Failed · Cancelled.")
    with db_session() as db: rows_ = q.nach_list(db)
    if not rows_: st.info("No accepted loan offers yet."); return
    df = pd.DataFrame(rows_).rename(columns={"application_id": "Application", "customer": "Customer", "loan_account": "Loan account", "loan_amount": "Loan", "roi": "ROI %", "tenure": "Tenure", "emi": "EMI",
                                             "due_date": "Next due", "nach_status": "NACH", "umrn": "UMRN", "bank": "Bank", "failure": "Failure reason", "principal": "Principal (next)", "interest": "Interest (next)", "outstanding_principal": "Outstanding principal"})
    st.dataframe(df, width="stretch", hide_index=True)
    if can(u["role"], "nach.manage"):
        st.subheader("Actions")
        sel = st.selectbox("Application", [r["application_id"] for r in rows_]); cur = next(r for r in rows_ if r["application_id"] == sel)
        st.markdown("Current status: " + pill(cur["nach_status"]), unsafe_allow_html=True)
        c = st.columns(4)
        if c[0].button("Verify & activate", type="primary"): act(lambda db: j.nach_action(db, j.get_app(db, sel), "ACTIVATE", u["email"]), ok="Mandate activated.")
        if c[1].button("Mark failed"): act(lambda db: j.nach_action(db, j.get_app(db, sel), "FAIL", u["email"], "Bank rejected mandate – signature mismatch"), ok="Mandate marked failed.")
        if c[2].button("Cancel mandate"): act(lambda db: j.nach_action(db, j.get_app(db, sel), "CANCEL", u["email"]), ok="Mandate cancelled.")


def page_finance():
    u = user(); page_title("Finance", "Customer income, exposure, pricing and disbursement.")
    with db_session() as db: rows_ = q.finance_list(db)
    if rows_:
        df = pd.DataFrame(rows_).rename(columns={"application_id": "Application", "customer": "Customer", "status": "Status", "monthly_income": "Monthly salary", "avg_balance": "Avg balance", "loan_amount": "Loan", "roi": "ROI %",
                                                 "fee": "Fee", "emi": "EMI", "tenure": "Tenure", "interest": "Interest", "total_repayment": "Total repayment", "nach": "NACH", "loan_status": "Loan status"}).drop(columns=["can_disburse"])
        st.dataframe(df, width="stretch", hide_index=True)
        ready = [r for r in rows_ if r["can_disburse"]]
        if can(u["role"], "finance.manage"):
            if ready:
                sel = st.selectbox("Ready for disbursal (mandate ACTIVE)", [r["application_id"] for r in ready])
                if st.button("Disburse", type="primary"): act(lambda db: j.disburse(db, j.get_app(db, sel), u["email"]), ok="Loan disbursed.")
            else: st.caption("No loans are ready for disbursal. A loan needs an accepted offer and an ACTIVE NACH mandate.")
    st.subheader("EMI calculator"); st.caption("EMI = P·r·(1+r)ⁿ / ((1+r)ⁿ − 1), r = ROI/12/100")
    c = st.columns(4); a = c[0].number_input("Loan amount", 10000.0, value=500000.0, step=10000.0); r = c[1].number_input("ROI %", 1.0, value=12.5, step=0.25); t = c[2].number_input("Tenure (m)", 1, value=36); f = c[3].number_input("Fee %", 0.0, value=2.0, step=0.25)
    s = emi_svc.loan_summary(a, r, int(t), f); kv([("EMI", inr(s["emi"], 2)), ("Total interest", inr(s["total_interest"], 2)), ("Total repayment", inr(s["total_repayment"], 2)), ("Processing fee", inr(s["processing_fee"], 2))], 4)


def page_collection():
    u = user(); page_title("Collections", "Repayment tracking, bounces and DPD buckets across active loans.")
    with db_session() as db: rows_ = q.collection_list(db)
    k = st.columns(4); k[0].metric("Total outstanding", inr(sum(r["outstanding"] for r in rows_))); k[1].metric("Overdue amount", inr(sum(r["overdue_amount"] for r in rows_)))
    k[2].metric("Accounts in DPD", f"{sum(1 for r in rows_ if r['dpd'] > 0)} of {len(rows_)}"); k[3].metric("Bounced EMIs", sum(r["bounce_count"] for r in rows_))
    st.subheader("Collection alerts")
    style = {"critical": ("#FFE9EE", "#F5A3B4"), "high": ("#FFF0E6", "#F7B98F"), "medium": ("#F6F1FF", "#CDBDF7"), "info": ("#EEF4FF", "#BBD0FA")}
    al = q.collection_alerts(rows_)
    for sev, r, msg in al:
        bg, bd = style[sev]; st.markdown(f'<div class="fkz-alert" style="background:{bg};border-color:{bd}"><b>{r["customer"]}</b> <code>{r["application_id"]}</code><br>{msg}</div>', unsafe_allow_html=True)
    if not al: st.success("No alerts")
    st.subheader("Collection dashboard")
    if rows_:
        df = pd.DataFrame([{"Customer": r["customer"], "Application ID": r["application_id"], "Loan account": r["loan_account"], "EMI": r["emi"], "Due date": r["due_date"], "Payment status": r["payment_status"],
                            "DPD": r["dpd"], "Bucket": r["bucket"], "Outstanding": r["outstanding"], "Overdue": r["overdue_amount"], "Last payment": r["last_payment"], "Next payment": r["next_due_date"]} for r in rows_])
        st.dataframe(df, width="stretch", hide_index=True)
    if can(u["role"], "collection.manage") and rows_:
        st.subheader("Actions")
        sel = st.selectbox("Loan", [r["application_id"] for r in rows_], format_func=lambda i: f"{i} – {next(r['customer'] for r in rows_ if r['application_id'] == i)}"); cur = next(r for r in rows_ if r["application_id"] == sel)
        c = st.columns(3)
        if cur["emi_id"] and c[0].button("Mark oldest unpaid EMI as paid", type="primary"):
            act(lambda db: (j.record_emi(db, db.get(mdl.EmiSchedule, cur["emi_id"]), "PAID", u["email"], mode="MANUAL"), j.refresh_collections(db)), ok="Payment recorded.")
        if c[1].button("Run NACH debit cycle (demo, all due EMIs)"): act(lambda db: j.run_due_cycle(db, u["email"]), ok="Debit cycle executed.")
        if cur["case"]:
            st.markdown("**Case notes** – status " + pill(cur["case"].status), unsafe_allow_html=True)
            for n in cur["case"].notes or []: st.markdown(f"- _{n['at']} · {n['by']}_: {n['note']}")
            note = st.text_input("Add note"); stt = st.selectbox("Case status", ["OPEN", "PTP", "RESOLVED"])
            if st.button("Save note"): act(lambda db: q.add_collection_note(db, sel, u["email"], note, stt), ok="Note saved.")


# ------------------------------------------------------------------ tech
def page_tech():
    u = user(); page_title("API Integrations & Monitoring", "All external services are simulated in this prototype.")
    with db_session() as db: apis, tables = q.tech_apis(db), q.table_counts(db)
    for a in apis:
        with st.container(border=True):
            c = st.columns([3, 1.4, 1.3, 2, 1.3, 1.6])
            c[0].markdown(f"**{a['name']}** " + pill("simulated", "slate"), unsafe_allow_html=True)
            c[1].markdown(("Active" if a["status"] == "ACTIVE" else "Down" if a["status"] == "DOWN" else "Degraded")); c[2].write(f"{a['avg_ms']} ms" if a["avg_ms"] is not None else "—")
            c[3].write(dt(a["last_called"], "%d %b %H:%M") if a["last_called"] else "never"); c[4].write(f"{a['rate']}% ({a['calls']})")
            if c[5].button("Restore" if a["disabled"] else "Take down", key=f"tg{a['key']}"): act(lambda db: q.toggle_api(db, a["key"], u["email"]), ok=f"{a['name']} {'restored' if a['disabled'] else 'taken down (simulated outage)'}.")
    st.caption("Columns: API · Status · Avg response · Last called · Success rate (calls).  Taking an API down makes customer steps that use it fail with a clear message.")
    st.subheader("Database"); st.dataframe(pd.DataFrame(tables), width="stretch", hide_index=True)


def page_audit():
    page_title("Audit Logs", "Stage changes, API calls, decisions and role-based views.")
    qs = st.text_input("Filter by action, actor or Application ID")
    with db_session() as db: logs = q.audit_logs(db, qs)
    st.dataframe(pd.DataFrame(logs)[["created_at", "application_id", "actor", "action", "success", "response_ms"]], width="stretch", hide_index=True, height=520)


def page_rbac():
    page_title("Roles & Access", "Permissions decide which sections of the same Application ID each role can see or act on.")
    perms = sorted({p for r in ROLES for p in PERMISSIONS[r]})
    df = pd.DataFrame({ROLE_LABELS[r]: ["Allowed" if p in PERMISSIONS[r] else "Not allowed" for p in perms] for r in ROLES}, index=perms)
    st.dataframe(df, width="stretch", height=600)
