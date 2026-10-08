"""
Journey orchestrator – the ONLY place where business steps mutate application data.
Routers (customer + internal) and the seed script both call these functions, so there is one code path.
Everything is keyed by application_id (e.g. FKZ-APP-2026-001234).
"""
import hashlib, random
from datetime import date, datetime, timedelta
from ..errors import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from .. import models as m
from ..config import CONSENT_VERSION, DEMO_OTP, UPLOAD_DIR
from ..security import hash_password
from . import api_registry, bureau_mock, decision_engine, document_verification as docv, eligibility_engine as elig_eng
from . import emi as emi_svc, statement_pipeline as sp
from .scoring_models import get_model

STAGES = [
    ("ACCOUNT_CREATED", "Account created"), ("OTP_VERIFIED", "OTP verified"), ("CONSENT_GIVEN", "Consent given"),
    ("BUREAU_VERIFICATION", "Bureau verification"), ("BUREAU_SCORECARD", "Bureau scorecard"),
    ("BANK_VERIFICATION", "Bank verification"), ("BANKING_SCORECARD", "Banking scorecard"),
    ("PROFILE_COMPLETED", "Profile completed"), ("LOAN_SELECTED", "Loan selected"), ("ELIGIBILITY_CHECK", "Eligibility check"),
    ("DOCUMENT_UPLOAD", "Document upload"), ("DOCUMENT_VERIFICATION", "Document verification"),
    ("APPLICATION_REVIEW", "Application review"), ("FINAL_SUBMISSION", "Final submission"), ("RISK_ASSESSMENT", "Risk assessment"),
    ("LOAN_DECISION", "Loan decision"), ("NACH", "NACH mandate"), ("EMI", "EMI schedule / disbursal"), ("COLLECTION", "Collection / repayment"),
]
STAGE_KEYS = [s for s, _ in STAGES]


# ------------------------------------------------------------------ helpers
def audit(db: Session, app_id: str | None, actor: str, action: str, detail: dict | None = None, success=True):
    db.add(m.AuditLog(application_id=app_id, actor=actor, action=action, detail=detail, success=success))


def log_stage(db: Session, app: m.Application, stage: str, actor: str = "SYSTEM"):
    exists = db.scalar(select(m.AuditLog.id).where(m.AuditLog.application_id == app.application_id, m.AuditLog.action == f"STAGE:{stage}"))
    if exists:
        return
    audit(db, app.application_id, actor, f"STAGE:{stage}")
    if STAGE_KEYS.index(stage) >= STAGE_KEYS.index(app.stage):
        app.stage = stage
    db.flush()


def has_stage(db: Session, app_id: str, stage: str) -> bool:
    return bool(db.scalar(select(m.AuditLog.id).where(m.AuditLog.application_id == app_id, m.AuditLog.action == f"STAGE:{stage}")))


def need(db: Session, app: m.Application, stage: str, msg: str):
    if not has_stage(db, app.application_id, stage):
        raise HTTPException(409, msg)


def timeline(db: Session, app: m.Application) -> list[dict]:
    logs = {r.action[6:]: r.created_at for r in db.scalars(select(m.AuditLog).where(
        m.AuditLog.application_id == app.application_id, m.AuditLog.action.like("STAGE:%")))}
    out, current_set = [], False
    for key, label in STAGES:
        done = key in logs
        state = "done" if done else ("current" if not current_set else "pending")
        if not done:
            current_set = True
        out.append({"key": key, "label": label, "state": state, "at": logs[key].isoformat() if done else None})
    return out


def get_app(db: Session, application_id: str) -> m.Application:
    app = db.scalar(select(m.Application).where(m.Application.application_id == application_id))
    if not app:
        raise HTTPException(404, "Application not found")
    return app


def latest(db: Session, model, app_id: str):
    return db.scalar(select(model).where(model.application_id == app_id).order_by(model.id.desc()))


def mask_mobile(s): return "••••••" + s[-4:]
def mask_email(e):
    n, d = e.split("@"); return n[:2] + "••••@" + d


# ------------------------------------------------------------------ 1. sales: registration
def register(db: Session, data: dict) -> tuple[m.User, m.Customer, m.Application]:
    if db.scalar(select(m.User.id).where(m.User.email == data["email"].lower())):
        raise HTTPException(409, "An account with this email already exists – please log in")
    y = date.today().year
    ncust = db.scalar(select(func.count(m.Customer.id))) or 0
    napp = db.scalar(select(func.count(m.Application.id))) or 0
    user = m.User(email=data["email"].lower(), password_hash=hash_password(data["password"]), full_name=data["full_name"], role="CUSTOMER")
    db.add(user); db.flush()
    cust = m.Customer(customer_id=f"FKZ-CUST-{100 + ncust + 1:06d}", user_id=user.id, full_name=data["full_name"], email=data["email"].lower(),
                      mobile=data["mobile"], pan=data["pan"].upper(), dob=data["dob"], annual_income=data["annual_income"],
                      income_range=data.get("income_range") or income_range(data["annual_income"]),
                      employment_type=data["employment_type"], profession=data["profession"])
    db.add(cust); db.flush()
    app = m.Application(application_id=f"FKZ-APP-{y}-{1000 + napp + 1:06d}", customer_pk=cust.id, stage="ACCOUNT_CREATED")
    db.add(app); db.flush()
    log_stage(db, app, "ACCOUNT_CREATED", cust.customer_id)
    audit(db, app.application_id, cust.customer_id, "EVENT:REGISTERED", {"customer_id": cust.customer_id})
    db.commit()
    return user, cust, app


def income_range(annual: float) -> str:
    return "Below ₹3L" if annual < 300000 else "₹3L–₹6L" if annual < 600000 else "₹6L–₹12L" if annual < 1200000 else "Above ₹12L"


# ------------------------------------------------------------------ 2. OTP
def _hash(otp: str) -> str: return hashlib.sha256(otp.encode()).hexdigest()


def send_otp(db: Session, app: m.Application, channel: str) -> dict:
    cust = app.customer
    target = cust.mobile if channel == "MOBILE" else cust.email
    api_registry.call_api(db, "OTP", "SYSTEM", app.application_id, lambda: True)
    db.add(m.OtpVerification(application_id=app.application_id, channel=channel, target=target, otp_hash=_hash(DEMO_OTP),
                             expires_at=datetime.utcnow() + timedelta(minutes=5)))
    db.commit()
    return {"channel": channel, "sent_to": mask_mobile(target) if channel == "MOBILE" else mask_email(target),
            "expires_in_seconds": 300, "demo_otp": DEMO_OTP, "note": "Simulated OTP provider – real SMS/e-mail is NOT sent"}


def verify_otp(db: Session, app: m.Application, channel: str, otp: str) -> dict:
    rec = db.scalar(select(m.OtpVerification).where(m.OtpVerification.application_id == app.application_id,
                                                     m.OtpVerification.channel == channel).order_by(m.OtpVerification.id.desc()))
    if not rec:
        raise HTTPException(409, "Request an OTP first")
    if rec.expires_at < datetime.utcnow():
        raise HTTPException(410, "OTP expired – please resend")
    if rec.attempts >= 5:
        raise HTTPException(429, "Too many attempts – please resend OTP")
    rec.attempts += 1
    if _hash(otp) != rec.otp_hash:
        db.commit()
        raise HTTPException(400, f"Incorrect OTP ({5 - rec.attempts} attempts left)")
    rec.verified = True
    cust = app.customer
    if channel == "MOBILE": cust.mobile_verified = True
    else: cust.email_verified = True
    if cust.mobile_verified and cust.email_verified:
        log_stage(db, app, "OTP_VERIFIED", cust.customer_id)
    db.commit()
    return {"mobile_verified": cust.mobile_verified, "email_verified": cust.email_verified}


def change_contact(db: Session, app: m.Application, mobile: str | None, email: str | None):
    c = app.customer
    if mobile: c.mobile, c.mobile_verified = mobile, False
    if email: c.email, c.email_verified = email.lower(), False
    audit(db, app.application_id, c.customer_id, "EVENT:CONTACT_CHANGED")
    db.commit()


# ------------------------------------------------------------------ 3. consent
CONSENT_SCOPES = ["PAN verification", "Credit bureau verification", "Financial information analysis", "Bank statement analysis", "Loan eligibility assessment"]


def give_consent(db: Session, app: m.Application, ip: str | None = None) -> m.Consent:
    need(db, app, "OTP_VERIFIED", "Verify mobile and e-mail OTP before giving consent")
    c = m.Consent(application_id=app.application_id, consent_status="GIVEN", consent_version=CONSENT_VERSION, scopes=CONSENT_SCOPES, ip_address=ip)
    db.add(c)
    log_stage(db, app, "CONSENT_GIVEN", app.customer.customer_id)
    db.commit()
    return c


# ------------------------------------------------------------------ 4. bureau + scorecard
def run_bureau(db: Session, app: m.Application, actor: str = "SYSTEM"):
    need(db, app, "CONSENT_GIVEN", "Customer consent is required before the bureau pull")
    cust = app.customer
    raw = api_registry.call_api(db, "BUREAU", actor, app.application_id, bureau_mock.fetch_report, cust.pan, cust.dob)
    rep = m.BureauReport(application_id=app.application_id, raw_response={k: v for k, v in raw.items()}, **{
        k: raw[k] for k in ("credit_score", "active_loans", "total_outstanding", "repayment_history_pct", "dpd", "credit_utilization_pct",
                            "recent_enquiries", "write_offs", "settlements", "overdue_amount", "monthly_obligation", "credit_history_years")})
    db.add(rep)
    log_stage(db, app, "BUREAU_VERIFICATION", actor)
    db.flush()
    model = get_model("bureau")
    res = model.score({"credit_score": rep.credit_score, "active_loans": rep.active_loans, "repayment_history_pct": rep.repayment_history_pct,
                       "dpd": rep.dpd, "total_outstanding": rep.total_outstanding, "credit_utilization_pct": rep.credit_utilization_pct,
                       "recent_enquiries": rep.recent_enquiries, "write_offs": rep.write_offs, "settlements": rep.settlements,
                       "age": elig_eng.age_on(cust.dob), "annual_income": cust.annual_income, "employment_type": cust.employment_type,
                       "profession": cust.profession})
    cs = m.CreditScore(application_id=app.application_id, model_name=model.name, bureau_score=rep.credit_score, **res)
    db.add(cs)
    log_stage(db, app, "BUREAU_SCORECARD", "SCORECARD_SERVICE")
    db.commit()
    return rep, cs


# ------------------------------------------------------------------ 5. banking data (both methods → common format)
def _ingest(db: Session, app: m.Application, txns: list[dict], bank: str, masked: str, source: str, file_name: str | None):
    # replace any earlier bank data for this application (re-fetch / re-upload)
    for mdl in (m.Transaction, m.BankStatement, m.BankAccount):
        db.query(mdl).filter(mdl.application_id == app.application_id).delete()
    acct = m.BankAccount(application_id=app.application_id, bank_name=bank, account_number_masked=masked, ifsc=sp.BANKS.get(bank, "UNKN0000000"),
                         holder_name=app.customer.full_name, source=source)
    db.add(acct); db.flush()
    st = m.BankStatement(application_id=app.application_id, bank_account_id=acct.id, source=source, file_name=file_name,
                         period_from=min(t["transaction_date"] for t in txns), period_to=max(t["transaction_date"] for t in txns), transaction_count=len(txns))
    db.add(st); db.flush()
    db.add_all([m.Transaction(application_id=app.application_id, statement_id=st.id, **t) for t in txns])
    log_stage(db, app, "BANK_VERIFICATION", "SYSTEM")
    metrics, monthly = sp.analyse(txns)
    if metrics["months"] < 3:
        db.rollback()
        raise HTTPException(422, f"Statement covers only {metrics['months']} month(s); at least 3 months are required")
    model = get_model("banking")
    res = model.score(metrics)
    db.add(m.BankingScore(application_id=app.application_id, model_name=model.name, score=res["score"], financial_health=res["financial_health"],
                          banking_risk=res["banking_risk"], metrics=metrics, monthly=monthly, breakdown=res["breakdown"]))
    log_stage(db, app, "BANKING_SCORECARD", "SCORECARD_SERVICE")
    log_stage(db, app, "PROFILE_COMPLETED", "SYSTEM")
    # bank statement doubles as the mandatory 'Bank Statement' document
    db.query(m.Document).filter(m.Document.application_id == app.application_id, m.Document.doc_type == "BANK_STATEMENT").delete()
    db.add(m.Document(application_id=app.application_id, doc_type="BANK_STATEMENT", file_name=file_name or "account-aggregator-statement.json",
                      file_path="", file_hash=hashlib.sha256(f"{app.application_id}{len(txns)}".encode()).hexdigest(), status="VERIFIED"))
    db.commit()
    return acct, st


def run_bank_aa(db: Session, app: m.Application, bank: str, actor: str = "SYSTEM"):
    need(db, app, "BUREAU_SCORECARD", "Complete bureau verification first")
    if bank not in sp.BANKS:
        raise HTTPException(422, f"Unsupported demo bank. Choose one of {list(sp.BANKS)}")
    payload = api_registry.call_api(db, "ACCOUNT_AGGREGATOR", actor, app.application_id, sp.aa_fetch, app.customer.pan, bank, app.customer.full_name)
    txns = sp.normalize_aa(app.application_id, payload)
    return _ingest(db, app, txns, bank, payload["maskedAccNumber"], "ACCOUNT_AGGREGATOR", None)


def upload_statement(db: Session, app: m.Application, filename: str, content: bytes, bank: str = "Manual Upload"):
    need(db, app, "BUREAU_SCORECARD", "Complete bureau verification first")
    low = filename.lower()
    try:
        if low.endswith(".csv"): txns, src = sp.parse_csv(app.application_id, content), "CSV"
        elif low.endswith(".pdf"): txns, src = sp.parse_pdf(app.application_id, content), "PDF"
        else: raise HTTPException(422, "Only PDF or CSV statements are supported")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(422, f"Could not read statement: {e}")
    return _ingest(db, app, txns, bank, "XXXXXX0000", src, filename)


# ------------------------------------------------------------------ 6. product selection + eligibility
def _prod(db, product_id):
    p = db.get(m.LoanProduct, product_id)
    if not p or not p.is_active:
        raise HTTPException(404, "Loan product not available")
    return p


def check_eligibility(db: Session, app: m.Application, product_id: int, amount: float, tenure: int, persist=True, ) -> dict:
    need(db, app, "BANKING_SCORECARD", "Complete bureau and bank verification first")
    p = _prod(db, product_id)
    if not (p.min_amount <= amount <= p.max_amount):
        raise HTTPException(422, f"Amount must be between ₹{p.min_amount:,.0f} and ₹{p.max_amount:,.0f}")
    if not (p.min_tenure <= tenure <= p.max_tenure):
        raise HTTPException(422, f"Tenure must be between {p.min_tenure} and {p.max_tenure} months")
    bureau, credit, banking = (latest(db, mdl, app.application_id) for mdl in (m.BureauReport, m.CreditScore, m.BankingScore))
    res = elig_eng.evaluate(app.customer, p, p.criteria, bureau, credit, banking, amount, tenure)
    if persist:
        db.add(m.LoanEligibility(application_id=app.application_id, product_id=p.id, status=res["status"], requested_amount=amount,
                                 requested_tenure=tenure, max_eligible_amount=res["max_eligible_amount"], offered_roi=res["offered_roi"],
                                 estimated_emi=res["estimated_emi"], dti_pct=res["dti_pct"], checks=res["checks"]))
        log_stage(db, app, "ELIGIBILITY_CHECK", "ELIGIBILITY_ENGINE")
        db.commit()
    return res


def select_loan(db: Session, app: m.Application, product_id: int, amount: float, tenure: int, purpose: str | None):
    need(db, app, "BANKING_SCORECARD", "Complete bureau and bank verification first")
    p = _prod(db, product_id)
    app.product_id, app.requested_amount, app.requested_tenure, app.purpose = p.id, amount, tenure, purpose
    log_stage(db, app, "LOAN_SELECTED", app.customer.customer_id)
    db.commit()
    return check_eligibility(db, app, product_id, amount, tenure)


# ------------------------------------------------------------------ 7. documents
def required_docs(db: Session, app: m.Application) -> list[str]:
    if app.product_id:
        return db.get(m.LoanProduct, app.product_id).criteria.required_documents
    return ["PAN", "AADHAAR", "BANK_STATEMENT", "INCOME_PROOF", "ADDRESS_PROOF"]


def documents_view(db: Session, app: m.Application) -> list[dict]:
    req = required_docs(db, app)
    docs = {d.doc_type: d for d in db.scalars(select(m.Document).where(m.Document.application_id == app.application_id))}
    out = []
    for t, label in docv.DOC_TYPES.items():
        d = docs.get(t)
        ver = latest_ver(db, d.id) if d else None
        out.append({"doc_type": t, "label": label, "required": t in req, "status": d.status if d else ("MISSING" if t in req else "NOT_UPLOADED"),
                    "document_id": d.id if d else None, "file_name": d.file_name if d else None,
                    "uploaded_at": d.uploaded_at.isoformat() if d else None,
                    "checks": {k: getattr(ver, k) for k in ("name_match", "dob_match", "document_number_valid", "validity_ok", "readable", "duplicate")} if ver else None,
                    "remarks": ver.remarks if ver else None})
    return out


def latest_ver(db, doc_id):
    return db.scalar(select(m.DocumentVerification).where(m.DocumentVerification.document_id == doc_id).order_by(m.DocumentVerification.id.desc()))


def upload_document(db: Session, app: m.Application, doc_type: str, filename: str, content: bytes) -> m.Document:
    if doc_type not in docv.DOC_TYPES:
        raise HTTPException(422, "Unknown document type")
    if doc_type == "BANK_STATEMENT":
        raise HTTPException(422, "Bank statement is provided in the Bank Data step (Account Aggregator or PDF/CSV upload)")
    if len(content) == 0 or len(content) > 5 * 1024 * 1024:
        raise HTTPException(422, "File must be non-empty and under 5 MB")
    safe = "".join(ch for ch in filename if ch.isalnum() or ch in "._-") or "file"
    folder = UPLOAD_DIR / app.application_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{doc_type}_{safe}"
    path.write_bytes(content)
    old = db.scalar(select(m.Document).where(m.Document.application_id == app.application_id, m.Document.doc_type == doc_type))
    if old:
        db.query(m.DocumentVerification).filter(m.DocumentVerification.document_id == old.id).delete()
        db.delete(old); db.flush()
    d = m.Document(application_id=app.application_id, doc_type=doc_type, file_name=filename, file_path=str(path),
                   file_hash=hashlib.sha256(content).hexdigest(), status="PROCESSING")
    db.add(d)
    db.flush()
    req = required_docs(db, app)
    have = {x.doc_type for x in db.scalars(select(m.Document).where(m.Document.application_id == app.application_id))}
    if all(t in have for t in req):
        log_stage(db, app, "DOCUMENT_UPLOAD", app.customer.customer_id)
    db.commit()
    return d


def verify_document(db: Session, doc: m.Document, actor="SYSTEM") -> m.DocumentVerification:
    app = get_app(db, doc.application_id)
    dup = bool(db.scalar(select(m.Document.id).where(m.Document.application_id == doc.application_id, m.Document.file_hash == doc.file_hash,
                                                      m.Document.id != doc.id, m.Document.doc_type != "BANK_STATEMENT")))
    res = api_registry.call_api(db, "DOCUMENT_VERIFICATION", actor, doc.application_id, docv.verify, app.customer, doc, dup)
    ver = m.DocumentVerification(document_id=doc.id, application_id=doc.application_id, **res)
    db.add(ver)
    doc.status = res["result"]
    db.flush()
    req = required_docs(db, app)
    docs = {d.doc_type: d for d in db.scalars(select(m.Document).where(m.Document.application_id == doc.application_id))}
    if all(t in docs and docs[t].status in ("VERIFIED", "REJECTED") for t in req):
        log_stage(db, app, "DOCUMENT_VERIFICATION", "DOC_VERIFICATION_SERVICE")
    db.commit()
    return ver


def review_summary(db: Session, app: m.Application) -> dict:
    need(db, app, "ELIGIBILITY_CHECK", "Select a loan and run the eligibility check first")
    docs = documents_view(db, app)
    missing = [d["label"] for d in docs if d["required"] and d["status"] in ("MISSING",)]
    rejected = [d["label"] for d in docs if d["status"] == "REJECTED"]
    pending = [d["label"] for d in docs if d["required"] and d["status"] in ("UPLOADED", "PROCESSING")]
    ready = not missing and not rejected and not pending
    if ready:
        log_stage(db, app, "APPLICATION_REVIEW", app.customer.customer_id)
        db.commit()
    prod = db.get(m.LoanProduct, app.product_id)
    el = latest(db, m.LoanEligibility, app.application_id)
    return {"ready_to_submit": ready, "missing": missing, "rejected": rejected, "pending": pending,
            "product": prod.name, "amount": app.requested_amount, "tenure": app.requested_tenure, "purpose": app.purpose,
            "eligibility_status": el.status, "estimated_emi": el.estimated_emi, "roi": el.offered_roi}


# ------------------------------------------------------------------ 8. submission → risk → decision
def submit_application(db: Session, app: m.Application) -> m.LoanDecision:
    summ = review_summary(db, app)
    if app.status not in ("IN_PROGRESS",):
        raise HTTPException(409, f"Application already {app.status}")
    # documents with issues are allowed to go to manual review; missing/pending are not
    if summ["missing"] or summ["pending"]:
        raise HTTPException(409, f"Upload and verify all required documents first. Missing: {summ['missing'] + summ['pending']}")
    log_stage(db, app, "APPLICATION_REVIEW", app.customer.customer_id)
    log_stage(db, app, "FINAL_SUBMISSION", app.customer.customer_id)
    app.status = "SUBMITTED"
    prod = db.get(m.LoanProduct, app.product_id)
    bureau, credit, banking = (latest(db, mdl, app.application_id) for mdl in (m.BureauReport, m.CreditScore, m.BankingScore))
    el = elig_eng.evaluate(app.customer, prod, prod.criteria, bureau, credit, banking, app.requested_amount, app.requested_tenure)
    risk = decision_engine.assess_risk(credit, banking, el["dti_pct"], prod.criteria.max_dti_pct)
    db.add(m.RiskAssessment(application_id=app.application_id, **risk))
    log_stage(db, app, "RISK_ASSESSMENT", "RISK_ENGINE")
    res = decision_engine.decide(el, risk, docs_ok=not summ["missing"], doc_issues=bool(summ["rejected"]), product=prod, criteria=prod.criteria, credit=credit, banking=banking)
    dec = m.LoanDecision(application_id=app.application_id, risk_category=risk["risk_category"], is_final=res["decision"] != "MANUAL_REVIEW", **res)
    db.add(dec)
    app.status = res["decision"]
    log_stage(db, app, "LOAN_DECISION", "DECISION_ENGINE")
    audit(db, app.application_id, "DECISION_ENGINE", f"EVENT:DECISION_{res['decision']}", {"reasons": res["reasons"]})
    db.commit()
    return dec


def manual_decision(db: Session, app: m.Application, user: m.User, decision: str, remarks: str, amount: float | None = None) -> m.LoanDecision:
    if app.status != "MANUAL_REVIEW":
        raise HTTPException(409, "Only applications in MANUAL_REVIEW can be decided manually")
    if not remarks.strip():
        raise HTTPException(422, "Remarks are mandatory for a manual decision")
    prod = db.get(m.LoanProduct, app.product_id)
    risk = latest(db, m.RiskAssessment, app.application_id)
    prev = latest(db, m.LoanDecision, app.application_id)
    if decision == "APPROVED":
        bureau, credit, banking = (latest(db, mdl, app.application_id) for mdl in (m.BureauReport, m.CreditScore, m.BankingScore))
        el = elig_eng.evaluate(app.customer, prod, prod.criteria, bureau, credit, banking, app.requested_amount, app.requested_tenure)
        cap = el["max_eligible_amount"] or app.requested_amount
        amt = min(amount or app.requested_amount, app.requested_amount, cap)
        roi = prod.risk_pricing.get(risk.risk_category, prod.roi_max)
        d = m.LoanDecision(application_id=app.application_id, decision="APPROVED", decided_by=user.email, risk_category=risk.risk_category,
                           approved_amount=amt, roi=roi, tenure=app.requested_tenure, emi=emi_svc.emi(amt, roi, app.requested_tenure),
                           reasons=["Approved after manual underwriting"] + (prev.reasons if prev else []), remarks=remarks)
    else:
        d = m.LoanDecision(application_id=app.application_id, decision="REJECTED", decided_by=user.email, risk_category=risk.risk_category,
                           reasons=["Rejected after manual underwriting"] + (prev.reasons if prev else []), remarks=remarks)
    db.add(d)
    app.status = d.decision
    audit(db, app.application_id, user.email, f"EVENT:MANUAL_{decision}", {"remarks": remarks})
    db.commit()
    return d


# ------------------------------------------------------------------ 9. offer → loan account → NACH → disbursal
def accept_offer(db: Session, app: m.Application, today: date | None = None, first_due: date | None = None) -> m.LoanAccount:
    dec = latest(db, m.LoanDecision, app.application_id)
    if not dec or dec.decision != "APPROVED":
        raise HTTPException(409, "No approved offer to accept")
    if db.scalar(select(m.LoanAccount.id).where(m.LoanAccount.application_id == app.application_id)):
        raise HTTPException(409, "Offer already accepted")
    prod = db.get(m.LoanProduct, app.product_id)
    summ = emi_svc.loan_summary(dec.approved_amount, dec.roi, dec.tenure, prod.processing_fee_pct)
    n = db.scalar(select(func.count(m.LoanAccount.id))) or 0
    loan = m.LoanAccount(loan_account_number=f"FKZ-LAN-{date.today().year}-{100 + n + 1:06d}", application_id=app.application_id,
                         principal=summ["principal"], roi=summ["roi"], tenure=summ["tenure"], emi=summ["emi"], processing_fee=summ["processing_fee"],
                         total_interest=summ["total_interest"], total_repayment=summ["total_repayment"])
    db.add(loan); db.flush()
    t = today or date.today()
    fd = first_due or emi_svc.add_months(t.replace(day=5), 1 if t.day <= 20 else 2)
    for r in emi_svc.amortization(loan.principal, loan.roi, loan.tenure, fd):
        db.add(m.EmiSchedule(loan_account_id=loan.id, application_id=app.application_id, **r))
    audit(db, app.application_id, app.customer.customer_id, "EVENT:OFFER_ACCEPTED", {"loan": loan.loan_account_number})
    db.commit()
    return loan


def setup_nach(db: Session, app: m.Application, bank: str | None = None, account: str | None = None, ifsc: str | None = None) -> m.NachMandate:
    loan = db.scalar(select(m.LoanAccount).where(m.LoanAccount.application_id == app.application_id))
    if not loan:
        raise HTTPException(409, "Accept the loan offer before setting up NACH")
    acct = latest(db, m.BankAccount, app.application_id)
    existing = latest(db, m.NachMandate, app.application_id)
    if existing and existing.status in ("SUBMITTED", "ACTIVE"):
        raise HTTPException(409, f"A mandate is already {existing.status}")
    nm = m.NachMandate(application_id=app.application_id, bank_name=bank or (acct.bank_name if acct else "HDFC"),
                       account_number_masked=account or (acct.account_number_masked if acct else "XXXXXX0000"),
                       ifsc=ifsc or (acct.ifsc if acct else "HDFC0000123"), max_amount=round(loan.emi * 1.25, -2) or loan.emi, status="PENDING")
    db.add(nm); db.flush()
    api_registry.call_api(db, "NACH_GATEWAY", app.customer.customer_id, app.application_id, lambda: True)
    nm.status, nm.umrn = "SUBMITTED", f"UMRN{random.randint(10**9, 10**10 - 1)}"
    log_stage(db, app, "NACH", app.customer.customer_id)
    db.commit()
    return nm


def nach_action(db: Session, app: m.Application, action: str, actor: str, reason: str | None = None) -> m.NachMandate:
    nm = latest(db, m.NachMandate, app.application_id)
    if not nm:
        raise HTTPException(404, "No mandate for this application")
    if action == "ACTIVATE" and nm.status == "SUBMITTED": nm.status, nm.failure_reason = "ACTIVE", None
    elif action == "FAIL" and nm.status in ("SUBMITTED", "PENDING"): nm.status, nm.failure_reason = "FAILED", reason or "Bank rejected mandate – signature mismatch"
    elif action == "CANCEL" and nm.status != "CANCELLED": nm.status = "CANCELLED"
    else: raise HTTPException(409, f"Cannot {action} a mandate in status {nm.status}")
    audit(db, app.application_id, actor, f"EVENT:NACH_{nm.status}")
    db.commit()
    return nm


def disburse(db: Session, app: m.Application, actor: str, on: date | None = None) -> m.LoanAccount:
    loan = db.scalar(select(m.LoanAccount).where(m.LoanAccount.application_id == app.application_id))
    nm = latest(db, m.NachMandate, app.application_id)
    if not loan: raise HTTPException(409, "No loan account")
    if loan.status != "OFFER_ACCEPTED": raise HTTPException(409, f"Loan already {loan.status}")
    if not nm or nm.status != "ACTIVE": raise HTTPException(409, "NACH mandate must be ACTIVE before disbursal")
    loan.status, loan.disbursed_on = "ACTIVE", on or date.today()
    loan.disbursed_amount = round(loan.principal - loan.processing_fee, 2)
    app.status = "DISBURSED"
    log_stage(db, app, "EMI", actor)
    audit(db, app.application_id, actor, "EVENT:DISBURSED", {"amount": loan.disbursed_amount})
    db.commit()
    return loan


# ------------------------------------------------------------------ 10. repayments + collection
def record_emi(db: Session, emi_row: m.EmiSchedule, outcome: str, actor: str, on: date | None = None, mode="NACH") -> m.Repayment:
    if emi_row.status == "PAID":
        raise HTTPException(409, "EMI already paid")
    on = on or date.today()
    app = get_app(db, emi_row.application_id)
    if outcome == "PAID":
        emi_row.status, emi_row.paid_on = "PAID", on
    else:
        emi_row.status = "BOUNCE"
    rp = m.Repayment(loan_account_id=emi_row.loan_account_id, application_id=emi_row.application_id, emi_id=emi_row.id, amount=emi_row.emi_amount if outcome == "PAID" else 0,
                     mode=mode, status="SUCCESS" if outcome == "PAID" else "BOUNCED", reference=f"RP{random.randint(10**8, 10**9)}", paid_on=on,
                     remarks=None if outcome == "PAID" else "NACH debit returned – insufficient funds")
    db.add(rp)
    log_stage(db, app, "COLLECTION", actor)
    audit(db, emi_row.application_id, actor, f"EVENT:EMI_{outcome}", {"installment": emi_row.installment_no})
    db.commit()
    return rp


def bucket_for(dpd: int) -> str:
    return "CURRENT" if dpd <= 0 else "1-30" if dpd <= 30 else "31-60" if dpd <= 60 else "60+"


def loan_position(db: Session, loan: m.LoanAccount, today: date | None = None) -> dict:
    t = today or date.today()
    rows = db.scalars(select(m.EmiSchedule).where(m.EmiSchedule.loan_account_id == loan.id).order_by(m.EmiSchedule.installment_no)).all()
    paid = [r for r in rows if r.status == "PAID"]
    overdue = [r for r in rows if r.status != "PAID" and r.due_date < t] if loan.status == "ACTIVE" else []
    dpd = max(((t - overdue[0].due_date).days if overdue else 0), 1 if any(r.status == "BOUNCE" for r in overdue) else 0)
    outstanding = round(sum(r.principal_component for r in rows if r.status != "PAID"), 2)
    nxt = next((r for r in rows if r.status != "PAID" and r.due_date >= t), None)
    bounces = sum(1 for r in rows if r.status == "BOUNCE")
    if loan.status != "ACTIVE": ps = "NOT_STARTED"
    elif overdue and any(r.status == "BOUNCE" for r in overdue) and dpd <= 30: ps = "BOUNCE"
    elif overdue: ps = {"1-30": "1-30 DPD", "31-60": "31-60 DPD", "60+": "60+ DPD"}[bucket_for(dpd)]
    elif nxt: ps = "PENDING"
    else: ps = "PAID"
    last_paid = max((r.paid_on for r in paid), default=None)
    return {"dpd": dpd, "bucket": bucket_for(dpd), "overdue_amount": round(sum(r.emi_amount for r in overdue), 2), "outstanding_principal": outstanding,
            "paid_count": len(paid), "bounce_count": bounces, "payment_status": ps, "last_payment": last_paid.isoformat() if last_paid else None,
            "next_due_date": nxt.due_date.isoformat() if nxt else None, "next_emi": nxt.emi_amount if nxt else None, "overdue_count": len(overdue)}


def refresh_collections(db: Session, today: date | None = None):
    for loan in db.scalars(select(m.LoanAccount).where(m.LoanAccount.status == "ACTIVE")):
        pos = loan_position(db, loan, today)
        case = db.scalar(select(m.CollectionCase).where(m.CollectionCase.loan_account_id == loan.id))
        if pos["overdue_count"]:
            if not case:
                case = m.CollectionCase(application_id=loan.application_id, loan_account_id=loan.id, notes=[])
                db.add(case)
            case.dpd, case.bucket, case.overdue_amount, case.bounce_count = pos["dpd"], pos["bucket"], pos["overdue_amount"], pos["bounce_count"]
            if case.status == "RESOLVED": case.status = "OPEN"
        elif case and case.status != "RESOLVED":
            case.status, case.dpd, case.bucket, case.overdue_amount = "RESOLVED", 0, "CURRENT", 0
    db.commit()


def run_due_cycle(db: Session, actor: str, today: date | None = None, bounce_ids: set[int] | None = None) -> int:
    """Simulates the NACH debit run for every due, unpaid EMI of ACTIVE loans (demo helper)."""
    t = today or date.today()
    n = 0
    for loan in db.scalars(select(m.LoanAccount).where(m.LoanAccount.status == "ACTIVE")):
        for r in db.scalars(select(m.EmiSchedule).where(m.EmiSchedule.loan_account_id == loan.id, m.EmiSchedule.status == "PENDING", m.EmiSchedule.due_date <= t)):
            record_emi(db, r, "BOUNCE" if bounce_ids and r.id in bounce_ids else "PAID", actor, on=r.due_date)
            n += 1
    refresh_collections(db, t)
    return n
