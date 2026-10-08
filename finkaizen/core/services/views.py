"""Role-based views over the ONE shared application record. Each section is gated by a permission (security.PERMISSIONS)."""
from sqlalchemy import select
from sqlalchemy.orm import Session
from .. import models as m
from ..security import PERMISSIONS
from ..serializers import mask_pan, row, rows
from . import journey as j


def build_view(db: Session, app: m.Application, role: str) -> dict:
    perms = PERMISSIONS[role]
    aid, c = app.application_id, app.customer
    prod = db.get(m.LoanProduct, app.product_id) if app.product_id else None
    dec = j.latest(db, m.LoanDecision, aid)
    loan = db.scalar(select(m.LoanAccount).where(m.LoanAccount.application_id == aid))
    banking = j.latest(db, m.BankingScore, aid)
    view = {"header": {"application_id": aid, "customer_id": c.customer_id, "customer_name": c.full_name, "status": app.status, "stage": app.stage,
                       "product": prod.name if prod else None, "created_at": app.created_at.isoformat()},
            "visible_sections": []}

    def put(name, value):
        view[name] = value
        view["visible_sections"].append(name)

    if "section.profile" in perms:
        put("profile", {"full_name": c.full_name, "email": c.email, "mobile": c.mobile, "pan": c.pan if role == "CREDIT_RISK" else mask_pan(c.pan),
                        "dob": c.dob.isoformat(), "annual_income": c.annual_income, "income_range": c.income_range,
                        "employment_type": c.employment_type, "profession": c.profession, "mobile_verified": c.mobile_verified, "email_verified": c.email_verified})
    if "section.profile_min" in perms:
        put("profile", {"full_name": c.full_name, "customer_id": c.customer_id, "mobile": "••••••" + c.mobile[-4:]})
    if "section.consent" in perms:
        put("consent", row(j.latest(db, m.Consent, aid)))
    if "section.product" in perms:
        put("product_selection", {"product": prod.name if prod else None, "amount": app.requested_amount, "tenure": app.requested_tenure, "purpose": app.purpose})
    if "section.bureau" in perms:
        put("bureau", row(j.latest(db, m.BureauReport, aid), exclude=("raw_response",)))
    if "section.credit_score" in perms:
        put("credit_score", row(j.latest(db, m.CreditScore, aid)))
    if "section.banking" in perms and banking:
        put("banking", row(banking))
    if "section.banking_balances" in perms and banking:
        put("banking_balances", {"avg_balance": banking.metrics["avg_balance"], "min_balance": banking.metrics["min_balance"], "max_balance": banking.metrics["max_balance"],
                                 "monthly_income": banking.metrics["monthly_income"], "monthly": [{"month": x["month"], "closing_balance": x["closing_balance"]} for x in banking.monthly]})
    if "section.risk" in perms:
        put("risk", row(j.latest(db, m.RiskAssessment, aid)))
    if "section.eligibility" in perms:
        put("eligibility", row(j.latest(db, m.LoanEligibility, aid)))
    if "section.eligibility_summary" in perms:
        e = j.latest(db, m.LoanEligibility, aid)
        put("eligibility_summary", {"status": e.status, "requested_amount": e.requested_amount, "offered_roi": e.offered_roi, "dti_pct": e.dti_pct} if e else None)
    if "section.decision" in perms:
        put("decision", row(dec))
    if "section.decision_summary" in perms and dec:
        put("decision_summary", {"decision": dec.decision, "approved_amount": dec.approved_amount, "roi": dec.roi, "tenure": dec.tenure, "emi": dec.emi})
    if "section.documents" in perms:
        put("documents", j.documents_view(db, app))
    if loan and "section.loan" in perms:
        put("loan", {**row(loan), "position": j.loan_position(db, loan)})
    if loan and "section.nach" in perms:
        put("nach", row(j.latest(db, m.NachMandate, aid)))
    if loan and "section.emi" in perms:
        put("emi_schedule", rows(db.scalars(select(m.EmiSchedule).where(m.EmiSchedule.loan_account_id == loan.id).order_by(m.EmiSchedule.installment_no))))
    if loan and "section.repayment" in perms:
        put("repayments", rows(db.scalars(select(m.Repayment).where(m.Repayment.loan_account_id == loan.id).order_by(m.Repayment.id.desc()))))
    if loan and "section.collection" in perms:
        put("collection", row(db.scalar(select(m.CollectionCase).where(m.CollectionCase.loan_account_id == loan.id))))
    if loan and "section.finance" in perms:
        fin = j.elig_eng.customer_financials(c, j.latest(db, m.BureauReport, aid), banking)
        put("finance", {"customer_income_annual": c.annual_income, "monthly_salary": fin["monthly_income"], "existing_emi": fin["existing_emi"],
                        "bank_balance_avg": banking.metrics["avg_balance"] if banking else None, "loan_amount": loan.principal, "roi": loan.roi,
                        "processing_fee": loan.processing_fee, "emi": loan.emi, "tenure": loan.tenure, "total_interest": loan.total_interest,
                        "total_repayment": loan.total_repayment, "disbursed_amount": loan.disbursed_amount})
    if "section.timeline" in perms:
        put("timeline", j.timeline(db, app))
    if "section.audit" in perms:
        put("audit", rows(db.scalars(select(m.AuditLog).where(m.AuditLog.application_id == aid).order_by(m.AuditLog.id.desc()).limit(60))))
    return view
