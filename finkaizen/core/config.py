import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'finkaizen.db'}")




UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)
CONSENT_VERSION = "v1.0-2026"
DEMO_BANNER = "Finkaizen Demo Environment – Simulated Financial Data"
DEMO_OTP = "123456"  # simulated OTP provider always issues this code (shown in UI for the demo)

SUPPORT_EMAIL = os.getenv("SUPPORT_EMAIL", "finkaizen.help@bank")   # "Need support?" opens an e-mail to this address
