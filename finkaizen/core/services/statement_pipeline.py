"""
Bank-data pipeline.

   Account Aggregator (JSON)  ─┐
   PDF statement              ─┼─►  normalize()  ─►  COMMON TRANSACTION FORMAT  ─►  banking scorecard
   CSV statement              ─┘

Common format keys: transaction_id, transaction_date, description, transaction_type, amount, balance,
                    category, merchant, reference_number
"""
import csv, hashlib, io, random, re, statistics
from collections import defaultdict
from datetime import date, datetime, timedelta
from .bureau_mock import scenario_for_pan

BANKS = {"HDFC": "HDFC0000123", "SBI": "SBIN0000456", "ICICI": "ICIC0000789", "IDFC FIRST BANK": "IDFB0000321",
         "AXIS BANK": "UTIB0000654", "KOTAK MAHINDRA BANK": "KKBK0000987", "PUNJAB NATIONAL BANK": "PUNB0000246", "BANK OF BARODA": "BARB0000135",
         "CANARA BANK": "CNRB0000579", "UNION BANK OF INDIA": "UBIN0000864", "YES BANK": "YESB0000312", "INDUSIND BANK": "INDB0000468",
         "BANK OF MAHARASHTRA": "MAHB0000753", "FEDERAL BANK": "FDRL0000291", "IDBI BANK": "IBKL0000147", "INDIAN BANK": "IDIB0000258",
         "BANK OF INDIA": "BKID0000369", "CENTRAL BANK OF INDIA": "CBIN0000471", "UCO BANK": "UCBA0000582", "RBL BANK": "RATN0000693",
         "BANDHAN BANK": "BDBL0000714", "AU SMALL FINANCE BANK": "AUBL0000825"}

# ------------------------------------------------------------------ categorisation
RULES = [  # (regex, category, merchant)
    (r"ECS RTN|CHQ RTN|CHEQUE RETURN|INSUFFICIENT FUND|ACH RTN|BOUNCE|RTN CHG", "BOUNCE", None),
    (r"SALARY|PAYROLL|SAL CR", "SALARY", None),
    (r"\bEMI\b|LOAN REPAY|ACH D|NACH|BAJAJ FIN|HDFC LTD|HOME LOAN|PERSONAL LOAN|CAR LOAN", "EMI", None),
    (r"RENT", "RENT", "Landlord"),
    (r"ATM|CASH WDL|CASH WITHDRAW|NWD", "CASH_WITHDRAWAL", "ATM"),
    (r"CASH DEP|CDM|CASH DEPOSIT", "CASH_DEPOSIT", None),
    (r"NETFLIX|SPOTIFY|PRIME|HOTSTAR", "RECURRING", None),
    (r"SIP|MUTUAL FUND|LIC |INSURANCE", "RECURRING", None),
    (r"ELECTRICITY|MSEDCL|AIRTEL|JIO|BROADBAND|GAS|WATER BILL", "UTILITY", None),
    (r"SWIGGY|ZOMATO|RESTAURANT|CAFE", "FOOD", None),
    (r"AMAZON|FLIPKART|MYNTRA|BIGBASKET|DMART|BLINKIT|GROCER", "SHOPPING", None),
    (r"UPI", "UPI", None),
]
MERCHANTS = ["SWIGGY", "ZOMATO", "AMAZON", "FLIPKART", "MYNTRA", "BIGBASKET", "DMART", "NETFLIX", "SPOTIFY", "AIRTEL", "JIO",
             "MSEDCL", "BLINKIT", "BAJAJ FINSERV", "HDFC LTD"]


def categorize(desc: str, ttype: str) -> tuple[str, str | None]:
    d = desc.upper()
    for rx, cat, merch in RULES:
        if re.search(rx, d):
            if cat == "SALARY" and ttype != "CREDIT":
                continue
            if cat in ("EMI", "RENT", "RECURRING", "UTILITY", "FOOD", "SHOPPING") and ttype == "CREDIT":
                continue
            m = merch or next((x.title() for x in MERCHANTS if x in d), None)
            if cat == "SALARY":
                mm = re.search(r"SALARY[- /]*([A-Z0-9 &.]+?)(?:[- /]\d|$)", d)
                m = mm.group(1).title().strip() if mm else "Employer"
            return cat, m
    return ("TRANSFER" if ttype == "CREDIT" else "OTHER"), None


def _txn_id(app_id: str, i: int, d: date, amt: float, desc: str) -> str:
    return "TXN" + hashlib.md5(f"{app_id}{i}{d}{amt}{desc}".encode()).hexdigest()[:12].upper()


def _finish(app_id: str, rows: list[dict]) -> list[dict]:
    out = []
    for i, r in enumerate(sorted(rows, key=lambda x: (x["date"], x.get("seq", 0)))):
        cat, merch = categorize(r["description"], r["type"])
        out.append({
            "transaction_id": _txn_id(app_id, i, r["date"], r["amount"], r["description"]),
            "transaction_date": r["date"], "description": r["description"][:290],
            "transaction_type": r["type"], "amount": round(r["amount"], 2), "balance": round(r["balance"], 2),
            "category": cat, "merchant": merch, "reference_number": r.get("ref"),
        })
    return out


# ------------------------------------------------------------------ METHOD A: simulated Account Aggregator
def _months_back(n: int, today: date | None = None) -> list[date]:
    today = today or date.today()
    y, m = today.year, today.month
    res = []
    for _ in range(n):
        m -= 1
        if m == 0:
            m, y = 12, y - 1
        res.append(date(y, m, 1))
    return res[::-1]


SCENARIOS = {  # generator knobs per scenario – tuned so scorecards land near A≈81 / B≈67 / C≈48
    "A": dict(salary=70000, salary_jitter=0, emi=12000, rent=15000, living=35800, cash=3000, sip=3000, open_bal=32000,
              bounces=0, salary_miss=[], late=[], cash_dep=0),
    "B": dict(salary=45000, salary_jitter=5000, emi=18000, rent=8000, living=18500, cash=3500, sip=0, open_bal=7000,
              bounces=0, salary_miss=[], late=[2], cash_dep=0),
    "C": dict(salary=30000, salary_jitter=3500, emi=20000, rent=6500, living=7000, cash=6000, sip=0, open_bal=1500,
              bounces=3, salary_miss=[1, 4], late=[2, 3], cash_dep=4000),
}


def aa_fetch(pan: str, bank: str, holder: str, today: date | None = None) -> dict:
    """Dummy AA: returns a FIP-style JSON payload (different shape from the normalised format on purpose)."""
    sc = SCENARIOS[scenario_for_pan(pan)]
    rnd = random.Random(f"{pan}{bank}")
    months = _months_back(6, today)
    bal = sc["open_bal"]
    txns = []
    seq = 0

    def add(d, narr, amount, typ, forced=False):
        nonlocal bal, seq
        if typ == "DEBIT" and not forced and bal - amount < 300:
            return
        bal += amount if typ == "CREDIT" else -amount
        seq += 1
        txns.append({"txnId": f"AA{seq:05d}", "valueDate": d.isoformat(), "narration": narr, "amount": f"{amount:.2f}",
                     "type": typ, "currentBalance": f"{bal:.2f}", "mode": "OTHERS", "reference": f"REF{rnd.randint(10**8, 10**9)}",
                     "_seq": seq})

    for mi, ms in enumerate(months):
        ev = []  # (day, narration, amount, type, kind) – applied in DATE order so the running balance is a real ledger
        if mi not in sc["salary_miss"]:
            day = 1 + (4 if mi in sc["late"] else rnd.randint(0, 2))
            sal = sc["salary"] + rnd.randint(-sc["salary_jitter"], sc["salary_jitter"]) if sc["salary_jitter"] else sc["salary"]
            ev.append((day, "NEFT-SALARY-NOVA TECH SOLUTIONS PVT LTD", sal, "CREDIT", "n"))
        else:
            ev.append((6, "IMPS FROM FRIEND", sc["salary"] * 0.25, "CREDIT", "n"))
        if sc["cash_dep"] and mi % 2 == 0:
            ev.append((9, "CASH DEP CDM BRANCH", sc["cash_dep"], "CREDIT", "n"))
        ev.append((3, "RENT TRF TO LANDLORD", sc["rent"], "DEBIT", "rent"))
        ev.append((7, "ACH D- BAJAJ FINSERV EMI", sc["emi"], "DEBIT", "emi"))
        living_parts = [("UPI/SWIGGY", .18), ("UPI/BIGBASKET", .22), ("UPI/AMAZON", .2), ("UPI/ZOMATO", .1), ("ELECTRICITY MSEDCL", .15), ("AIRTEL POSTPAID", .15)]
        for k, (nm, share) in enumerate(living_parts):
            ev.append((10 + k * 3, nm, round(sc["living"] * share * rnd.uniform(0.9, 1.1), 2), "DEBIT", "n"))
        ev.append((18 + 0, "ATM WDL CASH", sc["cash"], "DEBIT", "n"))
        if sc["sip"]:
            ev.append((20, "SIP MUTUAL FUND ECS", sc["sip"], "DEBIT", "n"))
        ev.append((22, "NETFLIX SUBSCRIPTION", 649, "DEBIT", "n"))
        if mi % 2 == 1 and sc["salary"] > 40000:
            ev.append((25, "UPI/MYNTRA", round(rnd.uniform(1500, 3500), 2), "DEBIT", "n"))
        for day, narr, amt, typ, kind in sorted(ev, key=lambda e: e[0]):
            d = ms.replace(day=day)
            if kind == "rent":
                add(d, narr, amt, typ, forced=bal - amt > 0)
            elif kind == "emi":
                if bal - amt < 0 and sc["bounces"]:
                    add(d, "ECS RTN CHGS INSUFFICIENT FUNDS EMI", 590, "DEBIT", forced=True)
                else:
                    add(d, narr, amt, typ, forced=True)
            else:
                add(d, narr, amt, typ)
    return {"fipId": bank, "maskedAccNumber": "XXXXXX" + str(rnd.randint(1000, 9999)), "holder": holder, "transactions": txns}


def normalize_aa(app_id: str, payload: dict) -> list[dict]:
    rows = [{"date": date.fromisoformat(t["valueDate"]), "description": t["narration"], "type": t["type"],
             "amount": float(t["amount"]), "balance": float(t["currentBalance"]), "ref": t.get("reference"),
             "seq": t.get("_seq", 0)} for t in payload["transactions"]]
    return _finish(app_id, rows)


# ------------------------------------------------------------------ METHOD B: manual CSV / PDF
DATE_FORMATS = ["%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d-%b-%Y", "%d %b %Y", "%d/%m/%y", "%d-%b-%y"]


def _pdate(s: str) -> date:
    s = s.strip()
    for f in DATE_FORMATS:
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            pass
    raise ValueError(f"Unrecognised date '{s}'")


def _pnum(s) -> float:
    s = str(s or "").upper().replace("₹", "").replace("RS.", "").replace("RS", "").replace(",", "").strip()
    s = re.sub(r"(CR|DR)$", "", s).strip()
    return float(s) if s not in ("", "-") else 0.0


def parse_csv(app_id: str, content: bytes) -> list[dict]:
    text = content.decode("utf-8-sig", errors="ignore")
    rdr = csv.DictReader(io.StringIO(text))
    if not rdr.fieldnames:
        raise ValueError("CSV has no header row")
    cols = {c.lower().strip(): c for c in rdr.fieldnames}

    def pick(*names):
        for n in names:
            for lc, orig in cols.items():
                if (lc == n) if len(n) <= 3 else (n in lc):  # short names ('dr', 'cr') must match the whole header
                    return orig
        return None

    c_date, c_desc = pick("txn date", "transaction date", "value date", "date"), pick("narration", "description", "particulars", "remarks")
    c_deb, c_cred = pick("debit", "withdrawal", "dr"), pick("credit", "deposit", "cr")
    c_amt, c_type, c_bal, c_ref = pick("amount"), pick("type", "dr/cr"), pick("balance"), pick("reference", "ref", "chq")
    if not (c_date and c_desc and c_bal):
        raise ValueError("CSV must contain Date, Description/Narration and Balance columns")
    rows = []
    for i, r in enumerate(rdr):
        if not (r.get(c_date) or "").strip():
            continue
        if c_deb and c_cred and (c_deb != c_cred):
            d, c = _pnum(r.get(c_deb)), _pnum(r.get(c_cred))
            typ, amt = ("DEBIT", d) if d else ("CREDIT", c)
        elif c_amt and c_type:
            typ = "CREDIT" if r[c_type].strip().upper().startswith(("C", "CR")) else "DEBIT"
            amt = _pnum(r[c_amt])
        else:
            raise ValueError("CSV needs Debit/Credit columns or Amount + Type columns")
        rows.append({"date": _pdate(r[c_date]), "description": r[c_desc].strip(), "type": typ, "amount": amt,
                     "balance": _pnum(r[c_bal]), "ref": (r.get(c_ref) or "").strip() or None, "seq": i})
    if not rows:
        raise ValueError("No transactions found in CSV")
    return _finish(app_id, rows)


DATE_RX = re.compile(r"^(\d{2}[/-]\d{2}[/-]\d{2,4}|\d{2}[- ][A-Za-z]{3}[- ]\d{2,4})\b\s*(.*)$")
MONEY_RX = re.compile(r"(?<![\d,.])(\d[\d,]*\.\d{2})(?:\s?(?:Cr|Dr|CR|DR))?(?![\d,.])")


def parse_pdf(app_id: str, content: bytes) -> list[dict]:
    """Text-based PDFs only. Handles both 'one row per line' and 'one cell per line' extraction layouts."""
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(content))
    text = "\n".join((p.extract_text() or "") for p in reader.pages)
    prev_bal = None
    om = re.search(r"opening balance[^\d]*([\d,]+\.\d{2})", text, re.I)
    if om:
        prev_bal = _pnum(om.group(1))
    blocks, cur = [], None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        m_ = DATE_RX.match(line)
        if m_:
            cur = {"date": m_.group(1), "text": m_.group(2)}
            blocks.append(cur)
        elif cur is not None and not re.match(r"(page|closing balance|total|statement)", line, re.I):
            cur["text"] += " " + line
    rows = []
    for i, b in enumerate(blocks):
        nums = MONEY_RX.findall(b["text"])
        if len(nums) < 2:
            continue
        desc = re.sub(r"\s+", " ", MONEY_RX.sub("", b["text"])).strip()
        amt, bal = _pnum(nums[-2]), _pnum(nums[-1])
        if prev_bal is not None:
            typ = "CREDIT" if bal > prev_bal else "DEBIT"
        else:
            typ = "CREDIT" if re.search(r"SALARY|CREDIT|DEP|NEFT CR|IMPS FROM|INTEREST", desc.upper()) else "DEBIT"
        prev_bal = bal
        rows.append({"date": _pdate(b["date"]), "description": desc, "type": typ, "amount": amt, "balance": bal, "ref": None, "seq": i})
    if not rows:
        raise ValueError("Could not read any transactions from the PDF (scanned/image PDFs are not supported in the prototype)")
    return _finish(app_id, rows)


# ------------------------------------------------------------------ analytics on the COMMON format
def analyse(txns: list[dict]) -> tuple[dict, list[dict]]:
    """Returns (metrics for the scorecard, per-month series for the charts)."""
    by_m = defaultdict(lambda: dict(credits=0.0, debits=0.0, salary=0.0, emi=0.0, expenses=0.0, balances=[], close=0.0))
    for t in txns:
        k = t["transaction_date"].strftime("%Y-%m")
        m = by_m[k]
        m["balances"].append(t["balance"])
        m["close"] = t["balance"]
        if t["transaction_type"] == "CREDIT":
            m["credits"] += t["amount"]
            if t["category"] == "SALARY":
                m["salary"] += t["amount"]
        else:
            m["debits"] += t["amount"]
            if t["category"] == "EMI":
                m["emi"] += t["amount"]
            elif t["category"] != "BOUNCE":
                m["expenses"] += t["amount"]
    keys = sorted(by_m)
    monthly = [{"month": k, "credits": round(by_m[k]["credits"]), "debits": round(by_m[k]["debits"]), "salary": round(by_m[k]["salary"]),
                "emi": round(by_m[k]["emi"]), "expenses": round(by_m[k]["expenses"]), "closing_balance": round(by_m[k]["close"]),
                "min_balance": round(min(by_m[k]["balances"]))} for k in keys]
    n = max(len(keys), 1)
    sal_by_m = [by_m[k]["salary"] for k in keys]
    sal_months = sum(1 for s in sal_by_m if s > 0)
    sal_vals = [s for s in sal_by_m if s > 0]
    avg_sal = statistics.mean(sal_vals) if sal_vals else 0
    non_transfer_credits = sum(t["amount"] for t in txns if t["transaction_type"] == "CREDIT" and t["category"] not in ("CASH_DEPOSIT",))
    monthly_income = avg_sal if avg_sal else non_transfer_credits / n
    bals = [t["balance"] for t in txns] or [0]
    total_debits = sum(t["amount"] for t in txns if t["transaction_type"] == "DEBIT")
    cash_wd = sum(t["amount"] for t in txns if t["category"] == "CASH_WITHDRAWAL")
    cash_dep = sum(t["amount"] for t in txns if t["category"] == "CASH_DEPOSIT")
    emi_total = sum(t["amount"] for t in txns if t["category"] == "EMI")
    bounces = [t for t in txns if t["category"] == "BOUNCE"]
    cheque_b = sum(1 for t in bounces if re.search(r"CHQ|CHEQUE", t["description"].upper()))
    rec_months = defaultdict(set)
    for t in txns:
        if t["category"] in ("RECURRING", "UTILITY"):
            rec_months[t["description"].upper()[:12]].add(t["transaction_date"].strftime("%Y-%m"))
    regularity = (statistics.mean(len(v) for v in rec_months.values()) / n) if rec_months else 0
    expenses_total = sum(by_m[k]["expenses"] for k in keys)
    metrics = {
        "months": n, "salary_months": sal_months, "salary_credits_total": round(sum(sal_vals)), "salary_credit_count": sal_months,
        "salary_cv": round(statistics.pstdev(sal_vals) / avg_sal, 3) if len(sal_vals) > 1 and avg_sal else (0 if sal_vals else 1),
        "monthly_income": round(monthly_income), "total_credits": round(sum(t["amount"] for t in txns if t["transaction_type"] == "CREDIT")),
        "total_debits": round(total_debits), "avg_balance": round(statistics.mean(bals)), "min_balance": round(min(bals)),
        "max_balance": round(max(bals)), "cheque_bounces": cheque_b, "txn_bounces": len(bounces) - cheque_b,
        "emi_monthly": round(emi_total / n), "emi_payments": sum(1 for t in txns if t["category"] == "EMI"),
        "recurring_payments": len(rec_months), "recurring_regularity": round(regularity, 2),
        "cash_deposits": round(cash_dep), "cash_withdrawals": round(cash_wd), "cash_share": round((cash_wd + cash_dep) / total_debits, 3) if total_debits else 0,
        "expense_ratio": round((expenses_total / n) / monthly_income, 3) if monthly_income else 1.0,
        "avg_monthly_expenses": round(expenses_total / n),
    }
    return metrics, monthly
