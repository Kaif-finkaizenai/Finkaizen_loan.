"""Finance maths: reducing-balance EMI  =  P·r·(1+r)^n / ((1+r)^n − 1),  r = annual ROI / 12 / 100."""
from datetime import date
import calendar


def emi(principal: float, annual_roi: float, months: int) -> float:
    r = annual_roi / 12 / 100
    if r == 0:
        return round(principal / months, 2)
    f = (1 + r) ** months
    return round(principal * r * f / (f - 1), 2)


def principal_for_emi(target_emi: float, annual_roi: float, months: int) -> float:
    """Inverse of emi(): the largest principal whose EMI fits a given monthly budget."""
    r = annual_roi / 12 / 100
    if target_emi <= 0:
        return 0.0
    if r == 0:
        return target_emi * months
    f = (1 + r) ** months
    return target_emi * (f - 1) / (r * f)


def add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def loan_summary(principal: float, roi: float, months: int, fee_pct: float = 0.0) -> dict:
    e = emi(principal, roi, months)
    total = round(e * months, 2)
    return {
        "principal": principal, "roi": roi, "tenure": months, "emi": e,
        "total_interest": round(total - principal, 2), "total_repayment": total,
        "processing_fee": round(principal * fee_pct / 100, 2),
    }


def amortization(principal: float, roi: float, months: int, first_due: date) -> list[dict]:
    e = emi(principal, roi, months)
    r = roi / 12 / 100
    bal, rows = principal, []
    for i in range(1, months + 1):
        interest = round(bal * r, 2)
        prin = round(e - interest, 2)
        if i == months:  # absorb rounding in the last instalment
            prin = round(bal, 2)
            e_i = round(prin + interest, 2)
        else:
            e_i = e
        closing = round(bal - prin, 2)
        rows.append({"installment_no": i, "due_date": add_months(first_due, i - 1), "opening_principal": round(bal, 2),
                     "principal_component": prin, "interest_component": interest, "emi_amount": e_i,
                     "closing_principal": max(closing, 0.0)})
        bal = closing
    return rows
