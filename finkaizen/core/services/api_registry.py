"""Simulated external APIs. Every call is wrapped so it is logged (audit_logs) for the Tech/IT monitoring screen."""
import random, time
from ..errors import HTTPException
from sqlalchemy.orm import Session
from .. import models

API_NAMES = {
    "BUREAU": "Bureau API", "ACCOUNT_AGGREGATOR": "Account Aggregator API", "OTP": "OTP API",
    "DOCUMENT_VERIFICATION": "Document Verification API", "AUTH": "Authentication Service",
    "NACH_GATEWAY": "NACH / Mandate Gateway",
}
# Tech team can flip these to simulate an outage.
DISABLED: set[str] = set()
SLEEP = True  # set False in tests/seed for speed


def call_api(db: Session, api: str, actor: str, application_id: str | None, fn, *args, **kwargs):
    start = time.time()
    if SLEEP:
        time.sleep(random.uniform(0.08, 0.25))
    if api in DISABLED:
        db.add(models.AuditLog(application_id=application_id, actor=actor, action=f"API:{api}", success=False,
                               response_ms=int((time.time() - start) * 1000) + 2000, detail={"error": "Service unavailable"}))
        db.commit()
        raise HTTPException(503, f"{API_NAMES[api]} is currently unavailable (simulated outage). Please retry later.")
    result = fn(*args, **kwargs)
    ms = int((time.time() - start) * 1000) + random.randint(40, 180)
    db.add(models.AuditLog(application_id=application_id, actor=actor, action=f"API:{api}", success=True, response_ms=ms,
                           detail={"status": 200}))
    db.commit()
    return result
