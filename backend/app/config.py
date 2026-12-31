import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# ============================================================
# Application directories
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

REPORTS_DIR = Path(
    os.getenv("REPORTS_DIR", BASE_DIR / "reports")
).resolve()

REPORTS_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# JWT authentication
# ============================================================

JWT_SECRET_KEY = os.getenv(
    "JWT_SECRET_KEY",
    ""
)

JWT_ALGORITHM = os.getenv(
    "JWT_ALGORITHM",
    "HS256"
)


# ============================================================
# Token encryption
# ============================================================

FERNET_KEY = os.getenv("FERNET_KEY", "")


# ============================================================
# Google Gmail OAuth
# ============================================================

GOOGLE_CLIENT_ID = os.getenv(
    "GOOGLE_CLIENT_ID",
    ""
)

GOOGLE_CLIENT_SECRET = os.getenv(
    "GOOGLE_CLIENT_SECRET",
    ""
)

GOOGLE_REDIRECT_URI = os.getenv(
    "GOOGLE_REDIRECT_URI",
    "http://localhost:8000/auth/gmail/callback"
)


# ============================================================
# Gmail API
# ============================================================

GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
]


# ============================================================
# Application settings
# ============================================================

APP_NAME = os.getenv(
    "APP_NAME",
    "EmailShield AI"
)

APP_ENV = os.getenv(
    "APP_ENV",
    "development"
)
