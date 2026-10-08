"""
Loan Criteria / Eligibility engine.

   PRODUCT CRITERIA (Product + Credit Risk own these)  +  CUSTOMER PROFILE  +  CREDIT SCORE  +  BANKING SCORE
   +  INCOME  +  EXISTING LIABILITIES  +  REQUESTED AMOUNT/TENURE   ──►  ELIGIBLE / CONDITIONALLY_ELIGIBLE / NOT_ELIGIBLE (+ why)
"""
from datetime import date
from . import emi as emi_svc

CAT_ORDER = {"LOW": 0, "MEDIUM": 1, "HIGH": 2}
inr = lambda v: "₹{:,.0f}".format(v)


def age_on(dob: date, today: date | None = None) -> int:
    t = today or date.today()
    return t.year - dob.year - ((t.month, t.day) < (dob.month, dob.day))


def customer_financials(customer, bureau, banking) -> dict:
    """Single place that derives income / obligations so every engine uses identical numbers."""
    declared = customer.annual_income / 12
    bank_income = banking.metrics["monthly_income"] if banking else 0
    income = bank_income if bank_income > 0 else declared
    existing = max(bureau.monthly_obligation if bureau else 0, banking.metrics["emi_monthly"] if banking else 0)
    return {"monthly_income": round(income), "declared_monthly_income": round(declared), "existing_emi": round(existing)}


def evaluate(customer, product, criteria, bureau, credit, banking, amount: float, tenure: int) -> dict:
    fin = customer_financials(customer, bureau, banking)
    income, existing = fin["monthly_income"], fin["existing_emi"]
    age = age_on(customer.dob)
    risk_cat = credit.risk_category
    roi = product.risk_pricing.get(risk_cat, product.roi_max)
    new_emi = emi_svc.emi(amount, roi, tenure)
    dti = round((existing + new_emi) / income * 100, 1) if income else 999.0
    existing_share = round(existing / income * 100, 1) if income else 999.0

    # max affordable principal under the DTI cap
    headroom = criteria.max_dti_pct / 100 * income - existing
    max_amt = 0.0
    if headroom > 0:
        max_amt = min(product.max_amount, emi_svc.principal_for_emi(headroom, roi, tenure))
        max_amt = float(int(max_amt // 1000 * 1000))  # round down to ₹1,000

    checks = []

    def chk(key, label, status, detail, required=None, actual=None):
        checks.append({"key": key, "label": label, "status": status, "detail": detail, "required": required, "actual": actual})

    chk("age", "Age", "pass" if criteria.min_age <= age <= criteria.max_age else "fail",
        f"Age {age} (allowed {criteria.min_age}–{criteria.max_age})", f"{criteria.min_age}-{criteria.max_age}", age)
    s = "pass" if income >= criteria.min_monthly_income * 1.1 else "warn" if income >= criteria.min_monthly_income else "fail"
    chk("income", "Monthly income", s, f"{inr(income)} verified vs minimum {inr(criteria.min_monthly_income)}", criteria.min_monthly_income, income)
    chk("employment", "Employment type", "pass" if customer.employment_type in criteria.employment_types else "fail",
        f"{customer.employment_type} (allowed: {', '.join(criteria.employment_types)})")
    cs, thr = bureau.credit_score, criteria.min_credit_score
    chk("credit_score", "Credit score", "fail" if cs < thr else "warn" if cs < thr + criteria.review_credit_buffer else "pass",
        f"Score {cs} vs minimum {thr}" + (" – close to cut-off" if thr <= cs < thr + criteria.review_credit_buffer else ""), thr, cs)
    bs = banking.score
    chk("banking_score", "Banking score", "fail" if bs < criteria.min_banking_score else "warn" if bs < criteria.min_banking_score + 5 else "pass",
        f"Score {bs:.0f} vs minimum {criteria.min_banking_score:.0f}", criteria.min_banking_score, bs)
    rep = "fail" if bureau.dpd > 30 or bureau.overdue_amount > 0 and bureau.dpd > 0 else "warn" if bureau.dpd > 0 or bureau.settlements or bureau.write_offs else "pass"
    chk("repayment", "Repayment history", rep, f"DPD {bureau.dpd}, overdue {inr(bureau.overdue_amount)}, repayment record {bureau.repayment_history_pct}%")
    chk("risk_category", "Bureau risk category", "fail" if CAT_ORDER[risk_cat] > CAT_ORDER[criteria.max_risk_category] else "pass",
        f"{risk_cat} risk (max allowed {criteria.max_risk_category})")

    if headroom <= 0:
        chk("dti", "Debt-to-income (DTI)", "fail", f"Existing EMI {inr(existing)} already uses {existing_share}% of income; cap is {criteria.max_dti_pct:.0f}%", criteria.max_dti_pct, dti)
    elif dti <= criteria.max_dti_pct:
        chk("dti", "Debt-to-income (DTI)", "pass", f"DTI after this loan {dti}% (cap {criteria.max_dti_pct:.0f}%)", criteria.max_dti_pct, dti)
    elif max_amt >= product.min_amount:
        chk("dti", "Debt-to-income (DTI)", "warn",
            f"Existing EMI {inr(existing)} is high – DTI would be {dti}% for {inr(amount)}. Maximum within policy: {inr(max_amt)}", criteria.max_dti_pct, dti)
    else:
        chk("dti", "Debt-to-income (DTI)", "fail", f"DTI {dti}% exceeds cap {criteria.max_dti_pct:.0f}% and no amount ≥ {inr(product.min_amount)} fits", criteria.max_dti_pct, dti)
    if headroom > 0 and dti <= criteria.max_dti_pct and existing_share > 35:
        checks[-1]["status"] = "warn"
        checks[-1]["detail"] += f" – existing EMI is {existing_share}% of income (slightly high)"
    if fin["declared_monthly_income"] and income < 0.85 * fin["declared_monthly_income"]:
        chk("income_match", "Declared vs bank income", "warn", f"Bank-verified {inr(income)} is below declared {inr(fin['declared_monthly_income'])}")

    st = "NOT_ELIGIBLE" if any(c["status"] == "fail" for c in checks) else \
         "CONDITIONALLY_ELIGIBLE" if any(c["status"] == "warn" for c in checks) else "ELIGIBLE"
    if st != "NOT_ELIGIBLE" and amount > max_amt > 0:
        pass
    return {"status": st, "checks": checks, "requested_amount": amount, "requested_tenure": tenure, "offered_roi": roi,
            "estimated_emi": new_emi, "dti_pct": dti, "max_eligible_amount": max_amt, "existing_emi": existing,
            "monthly_income": income, "risk_category": risk_cat}
