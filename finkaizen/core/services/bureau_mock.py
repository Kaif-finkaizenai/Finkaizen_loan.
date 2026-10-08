"""DUMMY credit-bureau API. Input: PAN + DOB. Output: bureau report. No real bureau is contacted."""
import hashlib
from datetime import date

PROFILES = {
    "A": dict(credit_score=782, active_loans=2, total_outstanding=425000, repayment_history_pct=98.5, dpd=0,
              credit_utilization_pct=32, recent_enquiries=2, write_offs=0, settlements=0, overdue_amount=0,
              monthly_obligation=12000, credit_history_years=8.5),
    "B": dict(credit_score=704, active_loans=3, total_outstanding=610000, repayment_history_pct=93.0, dpd=0,
              credit_utilization_pct=55, recent_enquiries=4, write_offs=0, settlements=0, overdue_amount=0,
              monthly_obligation=18000, credit_history_years=5.0),
    "C": dict(credit_score=612, active_loans=4, total_outstanding=520000, repayment_history_pct=78.0, dpd=45,
              credit_utilization_pct=82, recent_enquiries=7, write_offs=0, settlements=1, overdue_amount=28000,
              monthly_obligation=20000, credit_history_years=4.0),
}
# Demo PANs → scenario. Any other PAN is mapped deterministically via a hash.
DEMO_PANS = {"ABCPA1111A": "A", "ABCPB2222B": "B", "ABCPC3333C": "C"}


def scenario_for_pan(pan: str) -> str:
    pan = pan.upper()
    if pan in DEMO_PANS:
        return DEMO_PANS[pan]
    if len(pan) >= 5 and pan.startswith("ABCP") and pan[4] in "ABC":  # ABCPA####A / ABCPB####B / ABCPC####C → scenario A/B/C
        return pan[4]
    h = int(hashlib.sha256(pan.encode()).hexdigest(), 16)
    return "AAABC"[h % 5]  # other PANs: mostly good profiles


def fetch_report(pan: str, dob: date) -> dict:
    sc = scenario_for_pan(pan)
    p = dict(PROFILES[sc])
    if pan.upper() not in DEMO_PANS:  # small deterministic jitter so non-demo PANs differ
        j = int(hashlib.sha256((pan + str(dob)).encode()).hexdigest(), 16) % 15
        p["credit_score"] += j - 7
    return {
        "provider": "MOCK_BUREAU", "pan": pan.upper(), "dob": dob.isoformat(), "scenario": sc,
        **p,
        "accounts": [
            {"type": "Home Loan" if sc == "A" else "Personal Loan", "lender": "Demo Bank Ltd", "status": "ACTIVE"},
            {"type": "Credit Card", "lender": "Demo Card Co", "status": "ACTIVE"},
        ][: max(p["active_loans"], 1) if p["active_loans"] < 3 else 2],
    }
