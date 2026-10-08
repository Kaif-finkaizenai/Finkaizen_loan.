"""
Risk assessment + final decision layer  (Credit Risk + Product + Finance).

  risk_score = 45% bureau risk + 35% (100 − banking score) + 20% DTI pressure
  REJECT  : any hard-fail in eligibility, or combined risk HIGH
  REVIEW  : any soft warning, MEDIUM combined risk, or document issues
  APPROVE : everything clean → amount = min(requested, policy maximum), ROI from the product's risk-pricing grid
"""
from . import emi as emi_svc

WARN_REASONS = {
    "credit_score": "Moderate credit score (close to cut-off)",
    "banking_score": "Banking score close to cut-off",
    "dti": "High existing liabilities",
    "income": "Income close to minimum requirement",
    "income_match": "Bank-verified income lower than declared",
    "repayment": "Past repayment irregularities on bureau",
}
FAIL_REASONS = {
    "age": "Age outside product criteria", "income": "Income below minimum requirement",
    "employment": "Employment type not permitted for this product", "credit_score": "Credit score below criteria",
    "banking_score": "Poor banking behaviour (banking score below criteria)", "repayment": "Poor repayment history",
    "risk_category": "Risk category above product limit", "dti": "High DTI (obligations too high for income)",
}


def assess_risk(credit, banking, dti_pct: float, max_dti: float) -> dict:
    dti_risk = round(min(dti_pct / max(max_dti * 1.6, 1), 1) * 100, 1)
    bank_risk = round(100 - banking.score, 1)
    combined = round(0.45 * credit.risk_score + 0.35 * bank_risk + 0.20 * dti_risk, 1)
    cat = "LOW" if combined < 30 else "MEDIUM" if combined < 55 else "HIGH"
    return {"bureau_risk": credit.risk_score, "banking_risk": bank_risk, "dti_risk": dti_risk, "combined_risk_score": combined, "risk_category": cat}


def decide(elig: dict, risk: dict, docs_ok: bool, doc_issues: bool, product, criteria, credit, banking) -> dict:
    checks = {c["key"]: c for c in elig["checks"]}
    fails = [FAIL_REASONS.get(c["key"], c["label"]) for c in elig["checks"] if c["status"] == "fail"]
    warns = [WARN_REASONS.get(c["key"], c["label"]) for c in elig["checks"] if c["status"] == "warn"]
    if risk["risk_category"] == "HIGH" and "High overall risk score" not in fails:
        fails.append("High overall risk score")
    if fails:
        return {"decision": "REJECTED", "reasons": fails, "approved_amount": None, "roi": None, "tenure": None, "emi": None}
    if "dti" in checks and checks["dti"]["status"] == "warn":
        warns.append("Additional income verification required")
    if risk["risk_category"] == "MEDIUM":
        warns.append("Moderate overall risk profile")
    if doc_issues or not docs_ok:
        warns.append("Document verification issues need review")
    if warns:
        reasons = list(dict.fromkeys(warns))
        return {"decision": "MANUAL_REVIEW", "reasons": reasons, "approved_amount": None, "roi": None, "tenure": None, "emi": None}
    amount = min(elig["requested_amount"], elig["max_eligible_amount"] or elig["requested_amount"])
    roi = product.risk_pricing.get(risk["risk_category"], product.roi_max)
    tenure = elig["requested_tenure"]
    reasons = ["Strong credit profile" if credit.risk_score < 25 else "Acceptable credit profile",
               "Stable salary credits" if banking.metrics["salary_months"] >= banking.metrics["months"] else "Salary credits verified",
               "Good banking behaviour", f"Low DTI ({elig['dti_pct']}%)", "Documents verified"]
    return {"decision": "APPROVED", "reasons": reasons, "approved_amount": amount, "roi": roi, "tenure": tenure,
            "emi": emi_svc.emi(amount, roi, tenure)}
