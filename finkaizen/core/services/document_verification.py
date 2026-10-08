"""Simulated document verification (OCR + checks). Deterministic; demo triggers via file name: 'blur', 'dup', 'expired', 'mismatch'."""
import re

DOC_TYPES = {
    "PAN": "PAN Card", "AADHAAR": "Aadhaar", "BANK_STATEMENT": "Bank Statement", "INCOME_PROOF": "Income Proof",
    "SALARY_SLIP": "Salary Slip", "ADDRESS_PROOF": "Address Proof", "EMPLOYMENT_PROOF": "Employment Proof",
    "EXISTING_LOAN_DOCS": "Existing Loan Documents", "OTHER": "Other Documents",
}


def verify(customer, doc, duplicate: bool) -> dict:
    n = doc.file_name.lower()
    name_ok = "mismatch" not in n
    dob_ok = "mismatch" not in n
    readable = "blur" not in n and "unreadable" not in n
    valid = "expired" not in n
    num_ok = True
    if doc.doc_type == "PAN":
        num_ok = bool(re.fullmatch(r"[A-Z]{5}[0-9]{4}[A-Z]", customer.pan.upper()))
    dup = duplicate or "dup" in n
    problems = []
    if not name_ok: problems.append("Name does not match application")
    if not dob_ok: problems.append("Date of birth mismatch")
    if not num_ok: problems.append("Invalid document number")
    if not valid: problems.append("Document expired")
    if not readable: problems.append("Document unreadable – please upload a clearer copy")
    if dup: problems.append("Duplicate file already uploaded")
    return {"name_match": name_ok, "dob_match": dob_ok, "document_number_valid": num_ok, "validity_ok": valid,
            "readable": readable, "duplicate": dup, "result": "REJECTED" if problems else "VERIFIED", "remarks": "; ".join(problems) or "All checks passed"}
