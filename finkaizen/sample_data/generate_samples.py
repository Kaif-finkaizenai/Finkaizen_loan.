"""Generates demo bank statements (CSV + PDF) in two *different* layouts to prove the common-format normaliser.
Run:  python sample_data/generate_samples.py"""
import csv, sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.services import statement_pipeline as sp

OUT = Path(__file__).resolve().parent


def fmt(v):  # Indian digit grouping
    s = f"{abs(v):.2f}"
    i, d = s.split(".")
    if len(i) > 3:
        head, tail = i[:-3], i[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:]); head = head[:-2]
        if head: parts.insert(0, head)
        i = ",".join(parts) + "," + tail
    return f"{i}.{d}"


def build(pan, name, tag, today=date(2026, 10, 4)):
    payload = sp.aa_fetch(pan, "HDFC", name, today)
    rows = sp.normalize_aa("X", payload)
    # CSV – layout 1: Date, Narration, Debit, Credit, Balance
    with open(OUT / f"statement_{tag}_layout1.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["Date", "Narration", "Chq/Ref No", "Debit", "Credit", "Balance"])
        for r in rows:
            w.writerow([r["transaction_date"].strftime("%d/%m/%Y"), r["description"], r["reference_number"],
                        f"{r['amount']:.2f}" if r["transaction_type"] == "DEBIT" else "", f"{r['amount']:.2f}" if r["transaction_type"] == "CREDIT" else "", f"{r['balance']:.2f}"])
    # CSV – layout 2: Transaction Date, Description, Amount, Dr/Cr, Closing Balance
    with open(OUT / f"statement_{tag}_layout2.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["Transaction Date", "Description", "Amount", "Dr/Cr", "Closing Balance"])
        for r in rows:
            w.writerow([r["transaction_date"].strftime("%Y-%m-%d"), r["description"], f"{r['amount']:.2f}", "CR" if r["transaction_type"] == "CREDIT" else "DR", f"{r['balance']:.2f}"])
    # PDF
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    st = getSampleStyleSheet()
    doc = SimpleDocTemplate(str(OUT / f"statement_{tag}.pdf"), pagesize=A4, leftMargin=20, rightMargin=20)
    first = rows[0]
    opening = first["balance"] + (first["amount"] if first["transaction_type"] == "DEBIT" else -first["amount"])
    els = [Paragraph("DEMO BANK – Statement of Account (SIMULATED DATA)", st["Title"]), Paragraph(f"Account Holder: {name}", st["Normal"]),
           Paragraph(f"Opening Balance: {fmt(opening)}", st["Normal"]), Spacer(1, 10)]
    data = [["Date", "Narration", "Debit", "Credit", "Balance"]]
    for r in rows:
        data.append([r["transaction_date"].strftime("%d/%m/%Y"), r["description"][:38],
                     fmt(r["amount"]) if r["transaction_type"] == "DEBIT" else "", fmt(r["amount"]) if r["transaction_type"] == "CREDIT" else "", fmt(r["balance"])])
    t = Table(data, repeatRows=1, colWidths=[62, 230, 70, 70, 80])
    t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 7), ("GRID", (0, 0), (-1, -1), .25, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey)]))
    els.append(t); doc.build(els)


if __name__ == "__main__":
    build("ABCPA1111A", "Aarav Mehta", "good")
    build("ABCPB2222B", "Neha Sharma", "medium")
    build("ABCPC3333C", "Rahul Verma", "weak")
    # a too-short statement to demonstrate validation
    lines = (OUT / "statement_good_layout1.csv").read_text().splitlines()
    (OUT / "statement_too_short.csv").write_text("\n".join(lines[:1] + lines[1:12]))
    for f in sorted(OUT.glob("statement_*")): print("wrote", f.name)
