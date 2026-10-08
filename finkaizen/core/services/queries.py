"""Read/query helpers used by the Streamlit pages (these replace the old HTTP routers)."""
from datetime import date
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from .. import models as m
from ..database import Base
from ..errors import HTTPException
from ..serializers import row, rows
from . import api_registry, emi as emi_svc, journey as j, statement_pipeline as sp
from .views import build_view


# ------------------------------------------------------------------ auth
def authenticate(db: Session, email: str, password: str) -> m.User:
    from ..security import verify_password
    u = db.scalar(select(m.User).where(m.User.email == email.strip().lower()))
    if not u or not u.is_active or not verify_password(password, u.password_hash):
        raise HTTPException(401, "Invalid e-mail or password")
    api_registry.call_api(db, "AUTH", u.email, None, lambda: True)
    return u


def demo_users(db: Session) -> list[dict]:
    from ..security import ROLE_LABELS
    notes = {"aarav@demo.in": "Approved – loan active", "neha@demo.in": "Manual review", "rahul@demo.in": "Rejected",
             "priya@demo.in": "Loan with a bounced EMI", "vikram@demo.in": "Loan with a recent bounce", "sunita@demo.in": "Long overdue (60+ DPD)",
             "meera@demo.in": "Stuck at documents", "karan@demo.in": "Just registered",
             "ishita@demo.in": "Approved – 2 EMIs paid", "arjun@demo.in": "Approved – 1 EMI paid", "fatima@demo.in": "Manual review", "rohan@demo.in": "Rejected",
             "divya@demo.in": "Stuck after bureau check", "aditya@demo.in": "Approved – new loan"}
    return [{"email": u.email, "name": u.full_name, "role": u.role, "label": ROLE_LABELS[u.role], "note": notes.get(u.email, "")}
            for u in db.scalars(select(m.User).order_by(m.User.id))]


def customer_app(db: Session, user_id: int) -> m.Application:
    cust = db.scalar(select(m.Customer).where(m.Customer.user_id == user_id))
    return db.scalar(select(m.Application).where(m.Application.customer_pk == cust.id).order_by(m.Application.id.desc()))


# ------------------------------------------------------------------ customer
def overview(db, app):
    aid = app.application_id
    credit, banking = j.latest(db, m.CreditScore, aid), j.latest(db, m.BankingScore, aid)
    tl = j.timeline(db, app)
    docs = j.documents_view(db, app)
    return {"customer": app.customer, "app": app, "timeline": tl, "progress": round(sum(t["state"] == "done" for t in tl) / len(tl) * 100),
            "credit": credit, "banking": banking, "eligibility": j.latest(db, m.LoanEligibility, aid),
            "docs_required": sum(d["required"] for d in docs), "docs_verified": sum(d["required"] and d["status"] == "VERIFIED" for d in docs),
            "last_done": next((t["key"] for t in reversed(tl) if t["state"] == "done"), "ACCOUNT_CREATED")}


def consent_doc(db, app):
    from ..config import CONSENT_VERSION
    c = j.latest(db, m.Consent, app.application_id)
    return {"title": "Credit Verification & Loan Assessment Request", "customer_name": app.customer.full_name, "application_id": app.application_id,
            "purpose": "Assess your loan application, verify identity and determine eligibility.", "scopes": j.CONSENT_SCOPES,
            "statement": "I agree and authorize Finkaizen to verify my PAN and retrieve my credit bureau information for assessing my loan application.",
            "version": CONSENT_VERSION, "given": c}


def banking_payload(db, app):
    aid = app.application_id
    txns = db.scalars(select(m.Transaction).where(m.Transaction.application_id == aid).order_by(m.Transaction.transaction_date, m.Transaction.id)).all()
    return {"score": j.latest(db, m.BankingScore, aid), "statement": j.latest(db, m.BankStatement, aid), "account": j.latest(db, m.BankAccount, aid),
            "transactions": rows(txns, exclude=("id", "application_id", "statement_id"))}


def loans_for(db, app, amount=None, purpose=None, tenure=None, income=None, employment=None, max_roi=None):
    j.need(db, app, "BANKING_SCORECARD", "Complete bureau and bank verification to see loans available for you")
    out = []
    for p in db.scalars(select(m.LoanProduct).where(m.LoanProduct.is_active == True).order_by(m.LoanProduct.id)):  # noqa: E712
        cr = p.criteria
        if purpose and p.purposes and purpose not in p.purposes: continue
        if amount and not (p.min_amount <= amount <= p.max_amount): continue
        if tenure and not (p.min_tenure <= tenure <= p.max_tenure): continue
        if income and income < cr.min_monthly_income: continue
        if employment and employment not in cr.employment_types: continue
        amt = max(p.min_amount, min(amount or 500000, p.max_amount))
        ten = max(p.min_tenure, min(tenure or 36, p.max_tenure))
        prev = j.check_eligibility(db, app, p.id, amt, ten, persist=False)
        if max_roi and prev["offered_roi"] > max_roi: continue
        out.append({"product": p, "criteria": cr, "preview": prev})
    return out


def loans_catalog(db, app, amount=None, purpose=None, tenure=None, income_range=None, employment=None, max_roi=None, loan_type=None):
    """Every active loan with its eligibility preview. Loans that do not match the user's search filters are NOT dropped –
    they come back with `filter_reasons` explaining why they do not match."""
    j.need(db, app, "BANKING_SCORECARD", "Complete bureau and bank verification to see loans available for you")
    out = []
    for p in db.scalars(select(m.LoanProduct).where(m.LoanProduct.is_active == True).order_by(m.LoanProduct.id)):  # noqa: E712
        cr, why = p.criteria, []
        if loan_type and p.name != loan_type: why.append(f"This is a {p.name}, not the {loan_type} you searched for")
        if purpose and p.purposes and purpose not in p.purposes: why.append(f"Purpose “{purpose}” is not offered (available: {', '.join(p.purposes)})")
        if amount and not (p.min_amount <= amount <= p.max_amount): why.append(f"Amount ₹{amount:,.0f} is outside the loan range ₹{p.min_amount:,.0f} – ₹{p.max_amount:,.0f}")
        if tenure and not (p.min_tenure <= tenure <= p.max_tenure): why.append(f"Tenure {tenure} months is outside {p.min_tenure}–{p.max_tenure} months")
        if income_range and not (income_range[0] <= cr.min_monthly_income <= income_range[1]):
            why.append(f"Minimum monthly income needed (₹{cr.min_monthly_income:,.0f}) is outside your selected range ₹{income_range[0]:,.0f} – ₹{income_range[1]:,.0f}")
        if employment and employment not in cr.employment_types: why.append(f"Not offered to {employment} applicants (accepted: {', '.join(cr.employment_types)})")
        amt = max(p.min_amount, min(amount or 500000, p.max_amount))
        ten = max(p.min_tenure, min(tenure or 36, p.max_tenure))
        prev = j.check_eligibility(db, app, p.id, amt, ten, persist=False)
        if max_roi and prev["offered_roi"] > max_roi: why.append(f"Your offered rate {prev['offered_roi']}% is above your maximum {max_roi}%")
        out.append({"product": p, "criteria": cr, "preview": prev, "filter_reasons": why})
    return out


def decision_payload(db, app):
    dec = j.latest(db, m.LoanDecision, app.application_id)
    if not dec:
        return None
    prod = db.get(m.LoanProduct, app.product_id)
    loan = db.scalar(select(m.LoanAccount).where(m.LoanAccount.application_id == app.application_id))
    return {"decision": dec, "product": prod, "loan": loan,
            "summary": emi_svc.loan_summary(dec.approved_amount, dec.roi, dec.tenure, prod.processing_fee_pct) if dec.decision == "APPROVED" else None}


def loan_payload(db, app):
    ln = db.scalar(select(m.LoanAccount).where(m.LoanAccount.application_id == app.application_id))
    if not ln:
        return None
    return {"loan": ln, "position": j.loan_position(db, ln), "mandate": j.latest(db, m.NachMandate, app.application_id),
            "schedule": rows(db.scalars(select(m.EmiSchedule).where(m.EmiSchedule.loan_account_id == ln.id).order_by(m.EmiSchedule.installment_no))),
            "repayments": rows(db.scalars(select(m.Repayment).where(m.Repayment.loan_account_id == ln.id).order_by(m.Repayment.id.desc())))}


# ------------------------------------------------------------------ internal
def dashboard(db):
    j.refresh_collections(db)
    apps = db.scalars(select(m.Application)).all()
    by_status: dict[str, int] = {}
    for a in apps:
        by_status[a.status] = by_status.get(a.status, 0) + 1
    pending_docs = sum(1 for a in apps if a.status == "IN_PROGRESS" and a.product_id and any(d["required"] and d["status"] in ("MISSING", "UPLOADED", "PROCESSING") for d in j.documents_view(db, a)))
    loans = db.scalars(select(m.LoanAccount).where(m.LoanAccount.status == "ACTIVE")).all()
    positions = [j.loan_position(db, l) for l in loans]
    buckets = {"CURRENT": 0, "1-30": 0, "31-60": 0, "60+": 0}
    for p in positions:
        buckets[p["bucket"]] += 1
    dist = {"<650": 0, "650-699": 0, "700-749": 0, "750+": 0}
    for s in db.scalars(select(m.BureauReport.credit_score)):
        dist["<650" if s < 650 else "650-699" if s < 700 else "700-749" if s < 750 else "750+"] += 1
    return {"kpis": {"total": len(apps), "approved": by_status.get("APPROVED", 0) + by_status.get("DISBURSED", 0), "review": by_status.get("MANUAL_REVIEW", 0),
                     "rejected": by_status.get("REJECTED", 0), "pending_docs": pending_docs,
                     "avg_credit": round(db.scalar(select(func.avg(m.BureauReport.credit_score))) or 0),
                     "avg_bank": round(db.scalar(select(func.avg(m.BankingScore.score))) or 0, 1),
                     "disbursed": round(sum(l.principal for l in loans)), "active_loans": len(loans),
                     "collected": round(db.scalar(select(func.coalesce(func.sum(m.Repayment.amount), 0)).where(m.Repayment.status == "SUCCESS")) or 0),
                     "overdue": round(sum(p["overdue_amount"] for p in positions))},
            "status": by_status, "buckets": buckets, "score_dist": dist,
            "funnel": [{"stage": label, "count": sum(1 for a in apps if j.STAGE_KEYS.index(a.stage) >= i)} for i, (_, label) in enumerate(j.STAGES)]}


def applications(db, role: str, q: str = "", status: str = ""):
    stmt = select(m.Application).join(m.Customer).order_by(m.Application.id.desc())
    if status: stmt = stmt.where(m.Application.status == status)
    if q: stmt = stmt.where(or_(m.Application.application_id.ilike(f"%{q}%"), m.Customer.full_name.ilike(f"%{q}%"), m.Customer.customer_id.ilike(f"%{q}%")))
    out = []
    for a in db.scalars(stmt):
        prod = db.get(m.LoanProduct, a.product_id) if a.product_id else None
        item = {"Application ID": a.application_id, "Customer": a.customer.full_name, "Product": prod.name if prod else "—",
                "Amount": a.requested_amount, "Stage": a.stage.replace("_", " ").title(), "Status": a.status, "Created": a.created_at.strftime("%d %b %Y")}
        if role == "CREDIT_RISK":
            cs, bs = j.latest(db, m.CreditScore, a.application_id), j.latest(db, m.BankingScore, a.application_id)
            item.update({"Credit": cs.bureau_score if cs else None, "Banking": round(bs.score) if bs else None, "Risk": cs.risk_category if cs else None})
        out.append(item)
    return out


def application_view(db, application_id: str, user: dict):
    app = j.get_app(db, application_id)
    j.audit(db, application_id, user["email"], f"VIEW:{user['role']}")
    db.commit()
    return build_view(db, app, user["role"])


PRODUCT_FIELDS = ("name", "description", "is_active", "purposes", "min_amount", "max_amount", "min_tenure", "max_tenure", "roi_min", "roi_max", "risk_pricing", "processing_fee_pct")
CRITERIA_FIELDS = ("min_age", "max_age", "min_monthly_income", "employment_types", "min_credit_score", "min_banking_score", "max_dti_pct", "max_risk_category", "required_documents", "review_credit_buffer")


def save_product(db, user_email: str, data: dict, crit: dict, product_id: int | None = None):
    if data["min_amount"] > data["max_amount"] or data["min_tenure"] > data["max_tenure"] or data["roi_min"] > data["roi_max"] or crit["min_age"] > crit["max_age"]:
        raise HTTPException(422, "Minimum values cannot exceed maximum values")
    if not data["name"].strip():
        raise HTTPException(422, "Product name is required")
    if product_id:
        p = db.get(m.LoanProduct, product_id)
        for k in PRODUCT_FIELDS: setattr(p, k, data[k])
        for k in CRITERIA_FIELDS: setattr(p.criteria, k, crit[k])
        j.audit(db, None, user_email, "EVENT:PRODUCT_UPDATED", {"code": p.code})
    else:
        code = data["name"].upper().replace(" ", "_")[:20]
        if db.scalar(select(m.LoanProduct.id).where(m.LoanProduct.code == code)):
            raise HTTPException(409, "A product with this name already exists")
        p = m.LoanProduct(code=code, **{k: data[k] for k in PRODUCT_FIELDS})
        p.criteria = m.LoanCriteria(**{k: crit[k] for k in CRITERIA_FIELDS})
        db.add(p)
        j.audit(db, None, user_email, "EVENT:PRODUCT_CREATED", {"code": code})
    db.commit()
    return p


def nach_list(db):
    out = []
    for ln in db.scalars(select(m.LoanAccount).order_by(m.LoanAccount.id.desc())):
        app = j.get_app(db, ln.application_id)
        nm = j.latest(db, m.NachMandate, ln.application_id)
        nxt = db.scalar(select(m.EmiSchedule).where(m.EmiSchedule.loan_account_id == ln.id, m.EmiSchedule.status != "PAID").order_by(m.EmiSchedule.installment_no))
        out.append({"application_id": ln.application_id, "customer": app.customer.full_name, "loan_account": ln.loan_account_number, "loan_amount": ln.principal,
                    "roi": ln.roi, "tenure": ln.tenure, "emi": ln.emi, "due_date": nxt.due_date if nxt else None, "nach_status": nm.status if nm else "NOT_REGISTERED",
                    "umrn": nm.umrn if nm else None, "bank": nm.bank_name if nm else None, "failure": nm.failure_reason if nm else None,
                    "principal": nxt.principal_component if nxt else None, "interest": nxt.interest_component if nxt else None,
                    "outstanding_principal": nxt.opening_principal if nxt else None})
    return out


def finance_list(db):
    out = []
    for app in db.scalars(select(m.Application).where(m.Application.status.in_(["APPROVED", "DISBURSED", "MANUAL_REVIEW"])).order_by(m.Application.id.desc())):
        v = build_view(db, app, "FINANCE")
        banking = j.latest(db, m.BankingScore, app.application_id)
        nm = j.latest(db, m.NachMandate, app.application_id)
        ln = v.get("loan")
        f = v.get("finance") or {}
        out.append({"application_id": app.application_id, "customer": app.customer.full_name, "status": app.status,
                    "monthly_income": banking.metrics["monthly_income"] if banking else None, "avg_balance": banking.metrics["avg_balance"] if banking else None,
                    "loan_amount": f.get("loan_amount"), "roi": f.get("roi"), "fee": f.get("processing_fee"), "emi": f.get("emi"), "tenure": f.get("tenure"),
                    "interest": f.get("total_interest"), "total_repayment": f.get("total_repayment"), "nach": nm.status if nm else None, "loan_status": ln["status"] if ln else None,
                    "can_disburse": bool(ln and ln["status"] == "OFFER_ACCEPTED" and nm and nm.status == "ACTIVE")})
    return out


def collection_list(db):
    j.refresh_collections(db)
    out = []
    for ln in db.scalars(select(m.LoanAccount).where(m.LoanAccount.status == "ACTIVE").order_by(m.LoanAccount.id.desc())):
        app = j.get_app(db, ln.application_id)
        pos = j.loan_position(db, ln)
        nxt = db.scalar(select(m.EmiSchedule).where(m.EmiSchedule.loan_account_id == ln.id, m.EmiSchedule.status != "PAID").order_by(m.EmiSchedule.installment_no))
        case = db.scalar(select(m.CollectionCase).where(m.CollectionCase.loan_account_id == ln.id))
        out.append({"application_id": ln.application_id, "customer": app.customer.full_name, "loan_account": ln.loan_account_number, "emi": ln.emi,
                    "due_date": nxt.due_date if nxt else None, "emi_id": nxt.id if nxt else None, "outstanding": pos["outstanding_principal"],
                    "case": case, **{k: pos[k] for k in ("payment_status", "dpd", "bucket", "overdue_amount", "last_payment", "next_due_date", "next_emi", "bounce_count")}})
    return out


def collection_alerts(rows_):
    out = []
    for r in rows_:
        if r["dpd"] > 60: out.append(("critical", r, f"{r['dpd']} DPD – overdue ₹{r['overdue_amount']:,.0f}. Escalate to legal / field recovery."))
        elif r["dpd"] > 30: out.append(("high", r, f"{r['dpd']} DPD – overdue ₹{r['overdue_amount']:,.0f}. Moves to 60+ in {61 - r['dpd']} days."))
        elif r["payment_status"] == "BOUNCE": out.append(("medium", r, f"EMI bounced (₹{r['overdue_amount']:,.0f}). Call customer and re-present NACH."))
        elif r["dpd"] > 0: out.append(("medium", r, f"{r['dpd']} DPD – overdue ₹{r['overdue_amount']:,.0f}."))
        elif r["next_due_date"] and (date.fromisoformat(r["next_due_date"]) - date.today()).days <= 3:
            out.append(("info", r, f"EMI ₹{r['next_emi']:,.0f} due on {r['next_due_date']} – send reminder."))
    order = {"critical": 0, "high": 1, "medium": 2, "info": 3}
    return sorted(out, key=lambda a: order[a[0]])


def add_collection_note(db, application_id, who, note, status=None):
    ln = db.scalar(select(m.LoanAccount).where(m.LoanAccount.application_id == application_id))
    case = db.scalar(select(m.CollectionCase).where(m.CollectionCase.loan_account_id == ln.id)) if ln else None
    if not case:
        raise HTTPException(404, "No collection case for this loan")
    case.notes = [*(case.notes or []), {"by": who, "at": date.today().isoformat(), "note": note}]
    if status: case.status = status
    db.commit()


def tech_apis(db):
    out = []
    for key, name in api_registry.API_NAMES.items():
        logs = db.scalars(select(m.AuditLog).where(m.AuditLog.action == f"API:{key}").order_by(m.AuditLog.id.desc()).limit(200)).all()
        n, ok = len(logs), sum(1 for l in logs if l.success)
        rate = round(ok / n * 100, 1) if n else 100.0
        down = key in api_registry.DISABLED
        out.append({"key": key, "name": name, "status": "DOWN" if down else "DEGRADED" if rate < 90 else "ACTIVE", "disabled": down,
                    "avg_ms": round(sum(l.response_ms or 0 for l in logs) / n) if n else None, "last_called": logs[0].created_at if logs else None, "rate": rate, "calls": n})
    return out


def toggle_api(db, key, who):
    api_registry.DISABLED.symmetric_difference_update({key})
    j.audit(db, None, who, "EVENT:API_TOGGLED", {"api": key, "disabled": key in api_registry.DISABLED})
    db.commit()


def audit_logs(db, q="", limit=200):
    stmt = select(m.AuditLog).order_by(m.AuditLog.id.desc()).limit(limit)
    if q:
        stmt = select(m.AuditLog).where(or_(m.AuditLog.action.ilike(f"%{q}%"), m.AuditLog.application_id.ilike(f"%{q}%"), m.AuditLog.actor.ilike(f"%{q}%"))).order_by(m.AuditLog.id.desc()).limit(limit)
    return rows(db.scalars(stmt))


def table_counts(db):
    return [{"table": t.name, "rows": db.scalar(select(func.count()).select_from(t))} for t in Base.metadata.sorted_tables]
