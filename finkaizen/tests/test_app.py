"""Run:  python tests/test_app.py   (or pytest -q)
1) full lifecycle through the business layer, incl. RBAC & rule gates
2) every Streamlit page rendered headlessly for the right role (no exceptions)"""
import os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/t.db"
sys.path.insert(0, str(ROOT))
from sqlalchemy import select
from core.database import Base, SessionLocal, engine
from core import models as m
from core.errors import HTTPException
from core.seed import run_seed
from core.services import api_registry, journey as j, queries as q
from core.services.views import build_view
Base.metadata.create_all(engine)
with SessionLocal() as _db:
    run_seed(_db)
api_registry.SLEEP = False
S = ROOT / "sample_data"


def raises(fn, *a, **k):
    try: fn(*a, **k)
    except HTTPException: return True
    return False


def test_lifecycle():
    with SessionLocal() as db:
        apps = {r["Customer"]: r for r in q.applications(db, "CREDIT_RISK")}
        assert apps["Aarav Mehta"]["Status"] == "DISBURSED" and apps["Neha Sharma"]["Status"] == "MANUAL_REVIEW" and apps["Rahul Verma"]["Status"] == "REJECTED"
        assert apps["Aarav Mehta"]["Credit"] == 782 and 80 <= apps["Aarav Mehta"]["Banking"] <= 83
        _, cust, app = j.register(db, dict(full_name="Test Customer", email="t@x.in", mobile="9876543210", pan="ABCPA9999A", dob=__import__("datetime").date(1990, 1, 1),
                                           annual_income=900000, employment_type="Salaried", profession="Engineer", password="secret1"))
        assert app.application_id.startswith("FKZ-APP-") and cust.customer_id.startswith("FKZ-CUST-")
        assert raises(j.give_consent, db, app)                                   # OTP first
        for ch in ("MOBILE", "EMAIL"):
            j.send_otp(db, app, ch)
            assert raises(j.verify_otp, db, app, ch, "000000")
            j.verify_otp(db, app, ch, "123456")
        assert raises(j.run_bureau, db, app)                                      # consent first
        j.give_consent(db, app)
        rep, cs = j.run_bureau(db, app)
        assert raises(q.loans_for, db, app)                                       # bank data first
        assert raises(j.upload_statement, db, app, "s.csv", (S / "statement_too_short.csv").read_bytes())
        j.upload_statement(db, app, "s.pdf", (S / "statement_good.pdf").read_bytes(), "HDFC")
        s1 = j.latest(db, m.BankingScore, app.application_id).score
        j.upload_statement(db, app, "s.csv", (S / "statement_good_layout2.csv").read_bytes(), "HDFC")
        assert abs(j.latest(db, m.BankingScore, app.application_id).score - s1) < 0.5          # PDF and CSV → same common format
        j.run_bank_aa(db, app, "HDFC")
        cards = q.loans_for(db, app); assert cards and cards[0]["product"].code == "PERSONAL_LOAN"
        pid = cards[0]["product"].id
        j.select_loan(db, app, pid, 500000, 36, "Travel")
        assert raises(j.submit_application, db, app)                              # docs missing
        for t in ["PAN", "AADHAAR", "INCOME_PROOF", "ADDRESS_PROOF"]:
            d = j.upload_document(db, app, t, f"{t}.pdf", f"doc {t}".encode()); assert j.verify_document(db, d).result == "VERIFIED"
        dec = j.submit_application(db, app); assert dec.decision == "APPROVED", dec.reasons
        assert raises(j.setup_nach, db, app)                                      # offer not accepted
        j.accept_offer(db, app); nm = j.setup_nach(db, app); assert nm.status == "SUBMITTED"
        assert raises(j.disburse, db, app, "fin")                                 # mandate not active
        j.nach_action(db, app, "ACTIVATE", "nach"); j.disburse(db, app, "fin"); assert db.get(m.Application, app.id).status == "DISBURSED"
        # RBAC
        v = lambda role: build_view(db, app, role)
        assert "bureau" in v("CREDIT_RISK") and "bureau" not in v("COLLECTION") and "bureau" not in v("FINANCE") and "banking" not in v("FINANCE")
        assert "emi_schedule" in v("COLLECTION") and "finance" in v("FINANCE") and "audit" in v("TECH") and "profile" not in v("TECH")
        # rejection path & manual review
        bad = j.register(db, dict(full_name="Bad Doc", email="b@x.in", mobile="9876543211", pan="ABCPA8888A", dob=__import__("datetime").date(1990, 1, 1), annual_income=900000, employment_type="Salaried", profession="X", password="secret1"))[2]
        for ch in ("MOBILE", "EMAIL"): j.send_otp(db, bad, ch); j.verify_otp(db, bad, ch, "123456")
        j.give_consent(db, bad); j.run_bureau(db, bad); j.run_bank_aa(db, bad, "SBI"); j.select_loan(db, bad, pid, 300000, 24, "Medical")
        for t in ["PAN", "AADHAAR", "INCOME_PROOF", "ADDRESS_PROOF"]:
            d = j.upload_document(db, bad, t, "pan_blur.pdf" if t == "PAN" else f"{t}.pdf", f"x{t}".encode()); j.verify_document(db, d)
        assert j.submit_application(db, bad).decision == "MANUAL_REVIEW"          # rejected doc → human review
        neha = j.get_app(db, apps["Neha Sharma"]["Application ID"]); risk_user = db.scalar(select(m.User).where(m.User.role == "CREDIT_RISK"))
        assert raises(j.manual_decision, db, neha, risk_user, "APPROVED", "  ")   # remarks mandatory
        assert j.manual_decision(db, neha, risk_user, "APPROVED", "Salary slips verified").decision == "APPROVED"
        # collection + tech
        col = {r["customer"]: r for r in q.collection_list(db)}
        assert col["Aarav Mehta"]["bucket"] == "CURRENT" and col["Sunita Rao"]["bucket"] == "60+"
        assert any(a[0] == "critical" for a in q.collection_alerts(list(col.values())))
        api_registry.DISABLED.add("BUREAU")
        fresh = j.register(db, dict(full_name="Out Age", email="o@x.in", mobile="9876543212", pan="ABCPA7777A", dob=__import__("datetime").date(1990, 1, 1), annual_income=1, employment_type="Salaried", profession="X", password="secret1"))[2]
        for ch in ("MOBILE", "EMAIL"): j.send_otp(db, fresh, ch); j.verify_otp(db, fresh, ch, "123456")
        j.give_consent(db, fresh); assert raises(j.run_bureau, db, fresh); api_registry.DISABLED.clear()
        assert q.dashboard(db)["kpis"]["total"] >= 11
        assert q.authenticate(db, "risk@demo.in", "demo1234").role == "CREDIT_RISK" and raises(q.authenticate, db, "risk@demo.in", "bad")


PAGES = {"CUSTOMER": ["page_journey", "page_verify", "page_credit", "page_bank", "page_loans", "page_documents", "page_decision", "page_loan"],
         "STAFF": ["page_dashboard", "page_applications", "page_products", "page_nach", "page_finance", "page_collection", "page_tech", "page_audit", "page_rbac"]}


def test_pages():
    from streamlit.testing.v1 import AppTest
    with SessionLocal() as db:
        users = {u.email: u for u in db.scalars(select(m.User))}
    cases = [("aarav@demo.in", "CUSTOMER", "customer_pages"), ("neha@demo.in", "CUSTOMER", "customer_pages"), ("rahul@demo.in", "CUSTOMER", "customer_pages"), ("karan@demo.in", "CUSTOMER", "customer_pages"), ("meera@demo.in", "CUSTOMER", "customer_pages"),
             ("risk@demo.in", "STAFF", "staff_pages"), ("sales@demo.in", "STAFF", "staff_pages"), ("nach@demo.in", "STAFF", "staff_pages"), ("collection@demo.in", "STAFF", "staff_pages"),
             ("product@demo.in", "STAFF", "staff_pages"), ("finance@demo.in", "STAFF", "staff_pages"), ("it@demo.in", "STAFF", "staff_pages")]
    n = 0
    for email, kind, mod in cases:
        u = users[email]
        for fn in PAGES[kind]:
            at = AppTest.from_string(f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom ui.{mod} import {fn}\n{fn}()", default_timeout=30)
            at.session_state["user"] = {"id": u.id, "email": u.email, "role": u.role, "full_name": u.full_name}
            at.run()
            assert not at.exception, (email, fn, [e.value for e in at.exception])
            n += 1
    # application detail for every internal role
    aid = "FKZ-APP-2026-001002"
    for email in ("risk@demo.in", "sales@demo.in", "nach@demo.in", "collection@demo.in", "product@demo.in", "finance@demo.in", "it@demo.in"):
        u = users[email]
        at = AppTest.from_string(f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom ui.staff_pages import render_detail\nrender_detail('{aid}')", default_timeout=30)
        at.session_state["user"] = {"id": u.id, "email": u.email, "role": u.role, "full_name": u.full_name}
        at.run(); assert not at.exception, (email, [e.value for e in at.exception]); n += 1
    # the real entry point: login page and a logged-in landing page
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30); at.run(); assert not at.exception, [e.value for e in at.exception]
    at.session_state["user"] = {"id": users["aarav@demo.in"].id, "email": "aarav@demo.in", "role": "CUSTOMER", "full_name": "Aarav Mehta"}; at.run(); assert not at.exception, [e.value for e in at.exception]
    print(f"{n} page renders OK")


if __name__ == "__main__":
    test_lifecycle(); print("LIFECYCLE OK")
    test_pages(); print("ALL CHECKS PASSED")
