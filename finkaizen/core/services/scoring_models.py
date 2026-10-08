"""
Pluggable scorecard layer.

Both scorecards sit behind a tiny interface (`score(features) -> dict`).  The prototype ships rule-based
models; to plug in a real ML model implement the same `score` method and register it in MODELS below
(or set env BUREAU_MODEL / BANKING_MODEL).  Nothing else in the system needs to change.
"""
import os
from typing import Protocol


def _clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


class ScoreModel(Protocol):
    name: str
    def score(self, features: dict) -> dict: ...


# ---------------------------------------------------------------- Bureau (risk: 0 best → 100 worst)
class RuleBasedBureauModel:
    name = "bureau_rules_v1"

    def score(self, f: dict) -> dict:
        income_annual = max(f.get("annual_income", 1), 1)
        parts = {
            "Credit score": round(_clamp((850 - f["credit_score"]) / 300) * 35, 1),
            "Days past due": round(min(f["dpd"], 90) / 90 * 15, 1),
            "Repayment history": round(_clamp((100 - f["repayment_history_pct"]) / 30) * 15, 1),
            "Credit utilization": round(_clamp((f["credit_utilization_pct"] - 30) / 60) * 10, 1),
            "Recent enquiries": round(_clamp(f["recent_enquiries"] / 6) * 8, 1),
            "Outstanding vs income": round(_clamp(f["total_outstanding"] / income_annual / 1.5) * 10, 1),
            "Write-offs / settlements": round(min(f.get("write_offs", 0) * 6 + f.get("settlements", 0) * 4, 10), 1),
            "Age & profession": round((2 if f["age"] < 25 else 0) + (1 if f["employment_type"] != "Salaried" else 0), 1),
        }
        risk = round(_clamp(sum(parts.values()) / 100) * 100, 1)
        cat = "LOW" if risk < 25 else "MEDIUM" if risk < 50 else "HIGH"
        return {"risk_score": risk, "risk_category": cat, "breakdown": parts}


# ---------------------------------------------------------------- Banking (score: 0 worst → 100 best)
def _lin(x, bad, good, pts):
    """Linear points between a 'bad' value (0 pts) and a 'good' value (full pts); works in either direction."""
    if good == bad:
        return pts
    return round(_clamp((x - bad) / (good - bad)) * pts, 1)


class RuleBasedBankingModel:
    name = "banking_rules_v1"

    def score(self, m: dict) -> dict:
        inc = max(m["monthly_income"], 1)
        parts = {
            "Salary consistency": round(_lin(m["salary_months"] / max(m["months"], 1), 0.3, 1.0, 12) + _lin(m["salary_cv"], 0.35, 0.05, 8), 1),
            "Expense-to-income": _lin(m["expense_ratio"], 1.0, 0.45, 20),
            "Balance adequacy": _lin(m["avg_balance"] / inc, 0.1, 1.0, 15),
            "Bounces": float(max(0, 15 - 5 * (m["cheque_bounces"] + m["txn_bounces"]))),
            "EMI burden": _lin(m["emi_monthly"] / inc, 0.6, 0.15, 15),
            "Minimum balance": _lin(m["min_balance"] / inc, 0.0, 0.15, 5),
            "Cash dependency": _lin(m["cash_share"], 0.3, 0.05, 5),
            "Recurring commitments": _lin(m["recurring_regularity"], 0.3, 0.9, 5),
        }
        score = round(sum(parts.values()), 1)
        health = "GOOD" if score >= 75 else "FAIR" if score >= 55 else "POOR"
        risk = "LOW" if score >= 70 else "MEDIUM" if score >= 55 else "HIGH"
        return {"score": score, "financial_health": health, "banking_risk": risk, "breakdown": parts}


MODELS = {"bureau": {"rules_v1": RuleBasedBureauModel}, "banking": {"rules_v1": RuleBasedBankingModel}}


def get_model(kind: str) -> ScoreModel:
    key = os.getenv(f"{kind.upper()}_MODEL", "rules_v1")
    return MODELS[kind][key]()
