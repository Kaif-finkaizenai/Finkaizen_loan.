"""Loan catalogue: makes sure the usual market products exist and are switched on (idempotent; safe on an existing database)."""
from sqlalchemy import select
from . import models as m

DOCS5 = ["PAN", "AADHAAR", "BANK_STATEMENT", "INCOME_PROOF", "ADDRESS_PROOF"]
BOTH = ["Salaried", "Self-Employed"]

# code -> (name, description, purposes, (min,max amt), (min,max tenure), (roi_min,roi_max), pricing, fee %, criteria dict)
EXTRA = {
    "GOLD_LOAN": ("Gold Loan", "Quick loan against your gold jewellery at low interest.", ["Medical", "Business Need", "Education", "Other"], (25000, 2500000), (6, 36), (9.0, 14.0),
                  {"LOW": 9.0, "MEDIUM": 11.5, "HIGH": 14.0}, 0.75,
                  dict(min_age=21, max_age=70, min_monthly_income=15000, employment_types=BOTH + ["Business Owner"], min_credit_score=650, min_banking_score=50, max_dti_pct=55,
                       max_risk_category="HIGH", required_documents=["PAN", "AADHAAR", "BANK_STATEMENT", "ADDRESS_PROOF"])),
    "LAP": ("Loan Against Property", "Raise large funds against your residential or commercial property.", ["Business Expansion", "Education", "Medical", "Debt Consolidation"], (500000, 30000000), (36, 180), (9.5, 12.5),
            {"LOW": 9.75, "MEDIUM": 10.75, "HIGH": 12.5}, 1.0,
            dict(min_age=25, max_age=65, min_monthly_income=50000, employment_types=BOTH + ["Business Owner"], min_credit_score=720, min_banking_score=65, max_dti_pct=55,
                 max_risk_category="MEDIUM", required_documents=DOCS5 + ["EMPLOYMENT_PROOF", "EXISTING_LOAN_DOCS"])),
    "TWO_WHEELER": ("Bike Loan", "Ride home a new or used bike / scooter with a low EMI.", ["New Bike", "Used Bike"], (30000, 500000), (6, 48), (10.5, 17.0),
                    {"LOW": 10.5, "MEDIUM": 13.5, "HIGH": 17.0}, 1.5,
                    dict(min_age=21, max_age=60, min_monthly_income=15000, employment_types=BOTH, min_credit_score=660, min_banking_score=55, max_dti_pct=50,
                         max_risk_category="MEDIUM", required_documents=["PAN", "AADHAAR", "BANK_STATEMENT", "ADDRESS_PROOF"])),
}


def ensure_catalog(db):
    """Switch on the standard products (Home, Vehicle, Education, Business, Consumer) and add Gold / LAP / Two-Wheeler if missing."""
    changed = False
    first_run = not db.scalar(select(m.AuditLog.id).where(m.AuditLog.action == "EVENT:CATALOG_ENABLED"))
    if first_run:   # only once, so a later deactivation by the Product team is respected
        for p in db.scalars(select(m.LoanProduct)):
            if not p.is_active:
                p.is_active = True
        db.add(m.AuditLog(application_id=None, actor="SYSTEM", action="EVENT:CATALOG_ENABLED", detail={}))
        changed = True
    if not db.scalar(select(m.AuditLog.id).where(m.AuditLog.action == "EVENT:CATALOG_V5")):   # friendlier market names (one time)
        for code, name, desc, purposes in (("VEHICLE_LOAN", "Car Loan", "Finance a new or used car.", ["New Car", "Used Car"]),
                                           ("TWO_WHEELER", "Bike Loan", "Ride home a new or used bike / scooter with a low EMI.", ["New Bike", "Used Bike"])):
            pr = db.scalar(select(m.LoanProduct).where(m.LoanProduct.code == code))
            if pr:
                pr.name, pr.description, pr.purposes = name, desc, purposes
        db.add(m.AuditLog(application_id=None, actor="SYSTEM", action="EVENT:CATALOG_V5", detail={}))
        changed = True
    have = set(db.scalars(select(m.LoanProduct.code)))
    for code, (name, desc, purposes, amt, ten, roi, pricing, fee, crit) in EXTRA.items():
        if code in have:
            continue
        p = m.LoanProduct(code=code, name=name, description=desc, purposes=purposes, min_amount=amt[0], max_amount=amt[1], min_tenure=ten[0], max_tenure=ten[1],
                          roi_min=roi[0], roi_max=roi[1], risk_pricing=pricing, processing_fee_pct=fee, is_active=True)
        p.criteria = m.LoanCriteria(**crit)
        db.add(p)
        changed = True
    if changed:
        db.commit()
