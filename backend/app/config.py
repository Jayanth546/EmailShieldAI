import os
from pathlib import Path
from urllib.parse import urlparse

from cryptography.fernet import Fernet
from dotenv import load_dotenv

load_dotenv()
def parse_csv_setting(name: str) -> list[str]:
    """Read a comma-separated environment variable."""
    return [
        item.strip()
        for item in os.getenv(name, "").split(",")
        if item.strip()
    ]

# ============================================================
# APPLICATION DIRECTORIES
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

REPORTS_DIR = Path(
    os.getenv("REPORTS_DIR", str(BASE_DIR / "reports"))
).expanduser().resolve()

REPORTS_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# APPLICATION SETTINGS
# ============================================================

APP_NAME = os.getenv("APP_NAME", "EmailShield AI").strip()
APP_ENV = os.getenv("APP_ENV", "development").strip().lower()

# ============================================================
# HOST AND CORS SECURITY
# ============================================================

ALLOWED_HOSTS_ENV = os.getenv("ALLOWED_HOSTS", "").strip()

ALLOWED_HOSTS = parse_csv_setting("ALLOWED_HOSTS")

if not ALLOWED_HOSTS and APP_ENV != "production":
    ALLOWED_HOSTS = [
        "localhost",
        "127.0.0.1",
        "testserver",
    ]

CORS_ALLOWED_ORIGINS = parse_csv_setting(
    "CORS_ALLOWED_ORIGINS"
)

if not CORS_ALLOWED_ORIGINS and APP_ENV != "production":
    CORS_ALLOWED_ORIGINS = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


# ============================================================
# JWT AUTHENTICATION
# ============================================================

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "").strip()
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256").strip().upper()

try:
    ACCESS_TOKEN_EXPIRE_MINUTES = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    )
except ValueError:
    ACCESS_TOKEN_EXPIRE_MINUTES = 0


# ============================================================
# TOKEN ENCRYPTION
# ============================================================

FERNET_KEY = os.getenv("FERNET_KEY", "").strip()


# ============================================================
# GOOGLE GMAIL OAUTH
# ============================================================

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()

GOOGLE_REDIRECT_URI = os.getenv(
    "GOOGLE_REDIRECT_URI",
    "http://localhost:8000/auth/google/callback",
).strip()

GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
]


# ============================================================
# STARTUP CONFIGURATION VALIDATION
# ============================================================

def validate_settings() -> None:
    """Validate required application and security settings."""

    errors = []

    # Environment
    allowed_environments = {
        "development",
        "test",
        "production",
    }

    if APP_ENV not in allowed_environments:
        errors.append(
            "APP_ENV must be development, test, or production."
        )

    # Host header validation
    if APP_ENV == "production" and not ALLOWED_HOSTS_ENV:
        errors.append(
            "ALLOWED_HOSTS must be explicitly configured in production."
        )

    if not ALLOWED_HOSTS:
        errors.append("At least one ALLOWED_HOSTS entry is required.")

    for host in ALLOWED_HOSTS:
        if (
            host == "*"
            or "://" in host
            or any(char in host for char in "/?#@ ")
        ):
            errors.append(
                f"Invalid ALLOWED_HOSTS entry: {host}"
            )

    # CORS origin validation
    for origin in CORS_ALLOWED_ORIGINS:
        parsed_origin = urlparse(origin)

        if (
            parsed_origin.scheme not in {"http", "https"}
            or not parsed_origin.netloc
            or parsed_origin.path not in {"", "/"}
            or parsed_origin.query
            or parsed_origin.fragment
            or parsed_origin.username
            or parsed_origin.password
        ):
            errors.append(
                f"Invalid CORS_ALLOWED_ORIGINS entry: {origin}"
            )

        elif (
            APP_ENV == "production"
            and parsed_origin.scheme != "https"
        ):
            errors.append(
                "Production CORS_ALLOWED_ORIGINS entries "
                "must use HTTPS."
            )

    # JWT secret
    placeholder_secrets = {
        "secret",
        "change-me",
        "changeme",
        "your-secret-key",
        "replace-with-a-strong-random-secret",
    }

    if not JWT_SECRET_KEY:
        errors.append("JWT_SECRET_KEY is missing.")
    elif len(JWT_SECRET_KEY.encode("utf-8")) < 32:
        errors.append(
            "JWT_SECRET_KEY must contain at least 32 bytes."
        )
    elif JWT_SECRET_KEY.lower() in placeholder_secrets:
        errors.append(
            "JWT_SECRET_KEY still contains a placeholder value."
        )

    # JWT algorithm
    if JWT_ALGORITHM != "HS256":
        errors.append(
            "JWT_ALGORITHM must be HS256."
        )

    # JWT expiration
    if ACCESS_TOKEN_EXPIRE_MINUTES <= 0:
        errors.append(
            "ACCESS_TOKEN_EXPIRE_MINUTES must be greater than zero."
        )

    # Fernet encryption key
    if not FERNET_KEY:
        errors.append("FERNET_KEY is missing.")
    else:
        try:
            Fernet(FERNET_KEY.encode("utf-8"))
        except (TypeError, ValueError):
            errors.append(
                "FERNET_KEY is invalid. Generate a valid Fernet key."
            )

    # Google OAuth credentials must be configured together.
    has_google_client_id = bool(GOOGLE_CLIENT_ID)
    has_google_client_secret = bool(GOOGLE_CLIENT_SECRET)

    if has_google_client_id != has_google_client_secret:
        errors.append(
            "GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET "
            "must both be configured or both be empty."
        )

    # Validate the OAuth redirect URI.
    parsed_redirect_uri = urlparse(GOOGLE_REDIRECT_URI)

    if (
        parsed_redirect_uri.scheme not in {"http", "https"}
        or not parsed_redirect_uri.netloc
    ):
        errors.append(
            "GOOGLE_REDIRECT_URI must be a valid HTTP or HTTPS URL."
        )

    if (
        APP_ENV == "production"
        and has_google_client_id
        and parsed_redirect_uri.scheme != "https"
    ):
        errors.append(
            "Production Google OAuth requires an HTTPS redirect URI."
        )

    # Reports directory
    try:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)

        if not REPORTS_DIR.is_dir():
            errors.append("REPORTS_DIR must point to a directory.")
        elif not os.access(REPORTS_DIR, os.W_OK):
            errors.append("REPORTS_DIR is not writable.")

    except OSError:
        errors.append(
            "REPORTS_DIR could not be created or accessed."
        )

    if errors:
        formatted_errors = "\n".join(
            f"- {error}" for error in errors
        )

        raise RuntimeError(
            "Application configuration validation failed:\n"
            f"{formatted_errors}"
        )
