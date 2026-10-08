"""Work assignment: when an application is submitted it is assigned to named people in the loan department.
Stored in the audit log (EVENT:ASSIGNED:<ROLE>) so no database migration is needed."""
from sqlalchemy import func, select
from .. import models as m
from ..security import ROLE_LABELS
from . import journey as j

TASKS = {"CREDIT_RISK": "Underwriting – document, credit and banking review",
         "NACH_OPS": "NACH mandate verification and activation",
         "FINANCE": "Disbursal and funds release"}


def _assign(db, app, role, actor="SYSTEM"):
    action = f"EVENT:ASSIGNED:{role}"
    if db.scalar(select(m.AuditLog.id).where(m.AuditLog.application_id == app.application_id, m.AuditLog.action == action)):
        return
    people = db.scalars(select(m.User).where(m.User.role == role, m.User.is_active == True).order_by(m.User.id)).all()  # noqa: E712
    if not people:
        return
    n = db.scalar(select(func.count(m.AuditLog.id)).where(m.AuditLog.action == action)) or 0
    who = people[n % len(people)]
    j.audit(db, app.application_id, actor, action, {"name": who.full_name, "email": who.email, "role": role, "role_label": ROLE_LABELS[role], "task": TASKS[role]})
    db.commit()


def ensure_assignments(db, app, decision=None):
    """Credit Risk on submission; NACH Ops + Finance as soon as the loan is approved."""
    _assign(db, app, "CREDIT_RISK")
    if decision is not None and decision.decision == "APPROVED":
        _assign(db, app, "NACH_OPS")
        _assign(db, app, "FINANCE")
    return assignments(db, app.application_id)


def assignments(db, application_id):
    rows = db.scalars(select(m.AuditLog).where(m.AuditLog.application_id == application_id, m.AuditLog.action.like("EVENT:ASSIGNED:%")).order_by(m.AuditLog.id)).all()
    return [{**r.detail, "at": r.created_at} for r in rows]


def decided_by_name(db, decision):
    """Human name for decision.decided_by (an e-mail for manual decisions, DECISION_ENGINE for automatic ones)."""
    if decision.decided_by == "DECISION_ENGINE":
        return "Automated decision engine"
    u = db.scalar(select(m.User).where(m.User.email == decision.decided_by))
    return f"{u.full_name} ({ROLE_LABELS[u.role]})" if u else decision.decided_by
