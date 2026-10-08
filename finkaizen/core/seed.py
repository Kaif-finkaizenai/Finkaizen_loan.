"""Seeds roles, internal users, loan products and six demo customers by running the REAL journey services (no shortcuts)."""
from datetime import date
from sqlalchemy import select
from sqlalchemy.orm import Session
from . import models as m
from .config import DEMO_OTP
from .security import ROLES, ROLE_LABELS, hash_password
from .services import api_registry, emi as emi_svc, journey as j

PW = "demo1234"
INTERNAL_USERS = [("sales@demo.in", "Sana Kapoor", "SALES"), ("risk@demo.in", "Rajiv Menon", "CREDIT_RISK"), ("nach@demo.in", "Divya Pillai", "NACH_OPS"),
                  ("collection@demo.in", "Imran Sheikh", "COLLECTION"), ("product@demo.in", "Ananya Rao", "PRODUCT"),
                  ("finance@demo.in", "Karthik Iyer", "FINANCE"), ("it@demo.in", "Tejas Kulkarni", "TECH")]

PERSONAL_DOCS = ["PAN", "AADHAAR", "BANK_STATEMENT", "INCOME_PROOF", "ADDRESS_PROOF"]


def _product(code, name, desc, purposes, amt, ten, roi, pricing, fee, active, crit):
    p = m.LoanProduct(code=code, name=name, description=desc, purposes=purposes, min_amount=amt[0], max_amount=amt[1], min_tenure=ten[0], max_tenure=ten[1],
                      roi_min=roi[0], roi_max=roi[1], risk_pricing=pricing, processing_fee_pct=fee, is_active=active)
    p.criteria = m.LoanCriteria(**crit)
    return p


def seed_reference(db: Session):
    for r in ROLES:
        db.add(m.Role(code=r, label=ROLE_LABELS[r]))
    for email, name, role in INTERNAL_USERS:
        db.add(m.User(email=email, full_name=name, role=role, password_hash=hash_password(PW)))
    both = ["Salaried", "Self-Employed"]
    db.add_all([
        _product("PERSONAL_LOAN", "Personal Loan", "Instant unsecured loan for life's planned and unplanned needs.",
                 ["Medical", "Wedding", "Travel", "Home Renovation", "Debt Consolidation", "Education", "Other"], (50000, 1000000), (12, 60), (11.5, 18.0),
                 {"LOW": 12.5, "MEDIUM": 15.0, "HIGH": 18.0}, 2.0, True,
                 dict(min_age=21, max_age=60, min_monthly_income=25000, employment_types=both, min_credit_score=700, min_banking_score=65, max_dti_pct=50,
                      max_risk_category="MEDIUM", required_documents=PERSONAL_DOCS)),
        _product("HOME_LOAN", "Home Loan", "Long-tenure secured loan to buy or construct a home.", ["Home Purchase", "Construction"], (500000, 50000000), (60, 360), (8.5, 10.5),
                 {"LOW": 8.75, "MEDIUM": 9.5, "HIGH": 10.5}, 0.5, False,
                 dict(min_age=23, max_age=65, min_monthly_income=40000, employment_types=both, min_credit_score=725, min_banking_score=65, max_dti_pct=55,
                      max_risk_category="MEDIUM", required_documents=PERSONAL_DOCS + ["EMPLOYMENT_PROOF"])),
        _product("VEHICLE_LOAN", "Vehicle Loan", "Finance for a new or used car / two-wheeler.", ["New Vehicle", "Used Vehicle"], (100000, 2500000), (12, 84), (9.0, 14.0),
                 {"LOW": 9.5, "MEDIUM": 11.5, "HIGH": 14.0}, 1.0, False,
                 dict(min_age=21, max_age=65, min_monthly_income=25000, employment_types=both, min_credit_score=700, min_banking_score=60, max_dti_pct=50,
                      max_risk_category="MEDIUM", required_documents=PERSONAL_DOCS)),
        _product("EDUCATION_LOAN", "Education Loan", "Fund higher education in India or abroad.", ["Higher Education", "Abroad Education"], (50000, 4000000), (12, 120), (9.5, 13.0),
                 {"LOW": 9.5, "MEDIUM": 11.0, "HIGH": 13.0}, 1.0, False,
                 dict(min_age=18, max_age=60, min_monthly_income=20000, employment_types=both, min_credit_score=680, min_banking_score=60, max_dti_pct=55,
                      max_risk_category="MEDIUM", required_documents=PERSONAL_DOCS)),
        _product("BUSINESS_LOAN", "Business Loan", "Working capital and expansion funding for business owners.", ["Working Capital", "Expansion", "Equipment"], (200000, 5000000), (12, 60), (13.0, 20.0),
                 {"LOW": 13.0, "MEDIUM": 16.0, "HIGH": 20.0}, 2.5, False,
                 dict(min_age=24, max_age=65, min_monthly_income=50000, employment_types=["Self-Employed", "Business Owner"], min_credit_score=700, min_banking_score=65,
                      max_dti_pct=50, max_risk_category="MEDIUM", required_documents=PERSONAL_DOCS + ["EMPLOYMENT_PROOF"])),
        _product("CONSUMER_LOAN", "Consumer Loan", "Small-ticket EMI financing for gadgets and appliances.", ["Electronics", "Appliances"], (10000, 200000), (3, 24), (14.0, 24.0),
                 {"LOW": 14.0, "MEDIUM": 18.0, "HIGH": 24.0}, 3.0, False,
                 dict(min_age=21, max_age=60, min_monthly_income=18000, employment_types=both, min_credit_score=650, min_banking_score=55, max_dti_pct=45,
                      max_risk_category="HIGH", required_documents=["PAN", "AADHAAR", "BANK_STATEMENT", "ADDRESS_PROOF"])),
    ])
    db.commit()


def _first_of(months_back: int) -> date:
    t = date.today()
    return emi_svc.add_months(t.replace(day=5), -months_back)


def journey(db: Session, *, name, email, mobile, pan, dob, annual, emp="Salaried", prof="Software Engineer", bank="HDFC", amount=500000, tenure=36,
            purpose="Home Renovation", stop_after="submit", docs_skip=(), back_k=None, emi_pattern=(), current=False):
    _, cust, app = j.register(db, dict(full_name=name, email=email, mobile=mobile, pan=pan, dob=dob, annual_income=annual, employment_type=emp, profession=prof, password=PW))
    if stop_after == "register":
        return app
    for ch in ("MOBILE", "EMAIL"):
        j.send_otp(db, app, ch)
        j.verify_otp(db, app, ch, DEMO_OTP)
    j.give_consent(db, app, "127.0.0.1")
    j.run_bureau(db, app, cust.customer_id)
    if stop_after == "bureau":
        return app
    j.run_bank_aa(db, app, bank, cust.customer_id)
    prod = db.scalar(select(m.LoanProduct).where(m.LoanProduct.code == "PERSONAL_LOAN"))
    j.select_loan(db, app, prod.id, amount, tenure, purpose)
    for t in PERSONAL_DOCS:
        if t == "BANK_STATEMENT" or t in docs_skip:
            continue
        d = j.upload_document(db, app, t, f"{t.lower()}_{cust.customer_id}.pdf", f"%PDF-1.4 demo {t} {cust.customer_id}".encode())
        j.verify_document(db, d)
    if stop_after == "docs":
        return app
    dec = j.submit_application(db, app)
    if dec.decision != "APPROVED" or back_k is None:
        return app
    loan = j.accept_offer(db, app, first_due=_first_of(back_k))
    j.setup_nach(db, app)
    j.nach_action(db, app, "ACTIVATE", "nach@demo.in")
    j.disburse(db, app, "finance@demo.in", on=emi_svc.add_months(_first_of(back_k), -1))
    sched = db.scalars(select(m.EmiSchedule).where(m.EmiSchedule.loan_account_id == loan.id).order_by(m.EmiSchedule.installment_no)).all()
    if current:   # healthy borrower: every EMI already due is paid, whatever today's date is
        emi_pattern = ["PAID" if r.due_date <= date.today() else "" for r in sched]
    for row, outcome in zip(sched, emi_pattern):
        if outcome == "PAID": j.record_emi(db, row, "PAID", "NACH_BATCH", on=row.due_date)
        elif outcome == "BOUNCE": j.record_emi(db, row, "BOUNCE", "NACH_BATCH", on=row.due_date)
    return app


def seed_demo(db: Session):
    api_registry.SLEEP = False
    y = date.today().year
    journey(db, name="Aarav Mehta", email="aarav@demo.in", mobile="9820011111", pan="ABCPA1111A", dob=date(1990, 5, 14), annual=840000, prof="Senior Software Engineer",
            amount=500000, tenure=36, back_k=3, emi_pattern=["PAID", "PAID", "PAID"], current=True)
    journey(db, name="Neha Sharma", email="neha@demo.in", mobile="9820022222", pan="ABCPB2222B", dob=date(1993, 9, 2), annual=540000, prof="Marketing Manager",
            bank="ICICI", amount=200000, tenure=36, purpose="Wedding")
    journey(db, name="Rahul Verma", email="rahul@demo.in", mobile="9820033333", pan="ABCPC3333C", dob=date(1995, 1, 21), annual=360000, prof="Sales Executive",
            bank="SBI", amount=150000, tenure=24, purpose="Medical")
    journey(db, name="Priya Nair", email="priya@demo.in", mobile="9820044444", pan="ABCPA3333A", dob=date(1991, 3, 8), annual=840000, prof="Product Designer",
            amount=300000, tenure=24, back_k=4, emi_pattern=["PAID", "PAID", "PAID", "BOUNCE"])
    journey(db, name="Vikram Singh", email="vikram@demo.in", mobile="9820055555", pan="ABCPA4444A", dob=date(1988, 11, 30), annual=840000, prof="Operations Lead",
            bank="IDFC FIRST BANK", amount=200000, tenure=12, back_k=3, emi_pattern=["PAID", "PAID", "BOUNCE"])
    journey(db, name="Sunita Rao", email="sunita@demo.in", mobile="9820066666", pan="ABCPA5555A", dob=date(1986, 7, 19), annual=840000, prof="Chartered Accountant", emp="Self-Employed",
            bank="SBI", amount=400000, tenure=36, back_k=5, emi_pattern=["PAID", "PAID", "BOUNCE"])
    journey(db, name="Meera Iyer", email="meera@demo.in", mobile="9820077777", pan="ABCPA6666A", dob=date(1992, 2, 11), annual=900000, prof="Architect", amount=250000, tenure=24,
            stop_after="docs", docs_skip=("INCOME_PROOF",))
    journey(db, name="Karan Malhotra", email="karan@demo.in", mobile="9820088888", pan="ABCPB7777B", dob=date(1994, 6, 6), annual=600000, stop_after="register")
    # ---- extra dummy customers so lists / charts look lived-in
    journey(db, name="Ishita Kapoor", email="ishita@demo.in", mobile="9820099001", pan="ABCPA8101A", dob=date(1990, 8, 17), annual=960000, prof="Data Scientist",
            bank="ICICI", amount=350000, tenure=24, back_k=2, emi_pattern=["PAID", "PAID"], current=True)
    journey(db, name="Arjun Reddy", email="arjun@demo.in", mobile="9820099002", pan="ABCPA8102A", dob=date(1989, 12, 3), annual=840000, prof="Product Manager",
            amount=300000, tenure=36, back_k=1, emi_pattern=["PAID"], current=True)
    journey(db, name="Fatima Khan", email="fatima@demo.in", mobile="9820099003", pan="ABCPB8103B", dob=date(1992, 4, 25), annual=520000, prof="HR Executive",
            bank="SBI", amount=250000, tenure=36, purpose="Wedding")
    journey(db, name="Rohan Das", email="rohan@demo.in", mobile="9820099004", pan="ABCPC8104C", dob=date(1996, 10, 9), annual=340000, prof="Delivery Executive",
            bank="SBI", amount=150000, tenure=24, purpose="Medical")
    journey(db, name="Divya Menon", email="divya@demo.in", mobile="9820099005", pan="ABCPA8105A", dob=date(1993, 1, 28), annual=780000, prof="UX Researcher", stop_after="bureau")
    journey(db, name="Aditya Joshi", email="aditya@demo.in", mobile="9820099006", pan="ABCPA8106A", dob=date(1991, 6, 12), annual=900000, prof="Civil Engineer",
            bank="IDFC FIRST BANK", amount=150000, tenure=18, back_k=1, emi_pattern=["PAID"], current=True)
    j.refresh_collections(db)
    api_registry.SLEEP = True


def run_seed(db: Session):
    if db.scalar(select(m.Role.id)):
        return False
    seed_reference(db)
    seed_demo(db)
    return True
