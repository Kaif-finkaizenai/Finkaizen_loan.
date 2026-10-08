"""Password hashing + role permissions (RBAC). Login state lives in Streamlit's session_state."""
import hashlib, hmac, os

ROLES = ["CUSTOMER", "SALES", "CREDIT_RISK", "NACH_OPS", "COLLECTION", "PRODUCT", "FINANCE", "TECH"]
ROLE_LABELS = {
    "CUSTOMER": "Customer", "SALES": "Sales", "CREDIT_RISK": "Credit Risk", "NACH_OPS": "Bank Operations / NACH",
    "COLLECTION": "Collection", "PRODUCT": "Product", "FINANCE": "Finance", "TECH": "Tech / IT",
}
PERMISSIONS = {
    "CUSTOMER": {"self.journey"},
    "SALES": {"app.read", "section.profile", "section.consent", "section.documents", "section.timeline", "section.product"},
    "CREDIT_RISK": {"app.read", "section.profile", "section.bureau", "section.credit_score", "section.banking", "section.risk",
                    "section.eligibility", "section.decision", "section.documents", "section.timeline", "decision.manual"},
    "NACH_OPS": {"app.read", "section.profile_min", "section.loan", "section.nach", "section.emi", "section.decision_summary", "section.timeline", "nach.manage"},
    "COLLECTION": {"app.read", "section.profile_min", "section.loan", "section.emi", "section.repayment", "section.collection", "section.timeline", "collection.manage"},
    "PRODUCT": {"app.read", "section.product", "section.eligibility_summary", "section.timeline", "product.manage"},
    "FINANCE": {"app.read", "section.profile_min", "section.finance", "section.loan", "section.emi", "section.banking_balances", "section.decision_summary", "section.timeline", "finance.manage"},
    "TECH": {"app.read", "section.timeline", "section.audit", "tech.manage"},
}


def hash_password(pw: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    return salt.hex() + "$" + hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 120_000).hex()


def verify_password(pw: str, stored: str) -> bool:
    salt_hex, _ = stored.split("$")
    return hmac.compare_digest(hash_password(pw, bytes.fromhex(salt_hex)), stored)


def can(role: str, perm: str) -> bool:
    return perm in PERMISSIONS.get(role, set())
