import json

from fastapi import APIRouter, Depends, HTTPException, Request
from googleapiclient.discovery import build
from pydantic import ValidationError

from app.auth.dependencies import get_current_user
from app.auth.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    hash_password,
    verify_password,
)
from app.database.db_service import DatabaseService
from app.middleware.security import LoginBruteForceMiddleware
from app.schemas.user_schema import Token, UserLogin, UserRegister
from app.services.gmail_oauth_service import (
    GmailOAuthService,
    OAuthFlowCapacityError,
)

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)

db = DatabaseService()
gmail_oauth = GmailOAuthService()


# ============================================================
# USER REGISTRATION
# ============================================================

@router.post("/register")
def register_user(user: UserRegister):

    existing_username = db.get_user_by_username(user.username)

    if existing_username:
        raise HTTPException(
            status_code=400,
            detail="Username already registered",
        )

    existing_email = db.get_user_by_email(user.email)

    if existing_email:
        raise HTTPException(
            status_code=400,
            detail="Email already registered",
        )

    hashed_password = hash_password(user.password)

    new_user = db.create_user(
        username=user.username,
        email=user.email,
        hashed_password=hashed_password,
    )

    return {
        "message": "User registered successfully",
        "user": {
            "id": new_user.id,
            "username": new_user.username,
            "email": new_user.email,
        },
    }


# ============================================================
# USER LOGIN
# ============================================================

@router.post("/login", response_model=Token)
async def login_user(request: Request):
    """
    Supports JSON and OAuth2 form login.

    Failed login attempts are tracked by client IP.
    """

    content_type = request.headers.get(
        "content-type",
        "",
    ).lower()

    # --------------------------------------------------------
    # Read login request
    # --------------------------------------------------------

    if "application/x-www-form-urlencoded" in content_type:

        form = await request.form()

        username = form.get("username")
        password = form.get("password")

    elif "application/json" in content_type:

        try:
            payload = await request.json()

        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise HTTPException(
                status_code=422,
                detail="Invalid JSON request body",
            ) from exc

        try:
            login_data = UserLogin.model_validate(payload)

        except ValidationError as exc:
            raise HTTPException(
                status_code=422,
                detail="Invalid login request",
            ) from exc

        username = login_data.username
        password = login_data.password

    else:
        raise HTTPException(
            status_code=415,
            detail="Unsupported content type",
        )

    # --------------------------------------------------------
    # Validate login fields
    # --------------------------------------------------------

    if (
        not isinstance(username, str)
        or not isinstance(password, str)
    ):
        raise HTTPException(
            status_code=422,
            detail="Username and password are required",
        )

    # Enforce limits for both JSON and form login.
    if len(username) > 100 or len(password) > 1024:
        raise HTTPException(
            status_code=422,
            detail="Invalid login request",
        )

    # --------------------------------------------------------
    # Identify client IP
    # --------------------------------------------------------

    client_ip = (
        request.client.host
        if request.client
        else "unknown"
    )

    # --------------------------------------------------------
    # Check brute-force protection
    # --------------------------------------------------------

    if LoginBruteForceMiddleware.is_blocked(client_ip):

        raise HTTPException(
            status_code=429,
            detail=(
                "Too many failed login attempts. "
                "Please try again later."
            ),
            headers={
                "Retry-After": "60",
            },
        )

    # --------------------------------------------------------
    # Find user
    # --------------------------------------------------------

    existing_user = db.get_user_by_login(username)

    if existing_user is None:

        # Perform password verification even for unknown usernames
        # to reduce username-enumeration timing differences.
        verify_password(
            password,
            DUMMY_PASSWORD_HASH,
        )

        LoginBruteForceMiddleware.record_failure(client_ip)

        raise HTTPException(
            status_code=401,
            detail="Invalid username or password",
        )

    # --------------------------------------------------------
    # Verify password
    # --------------------------------------------------------

    password_valid = verify_password(
        password,
        existing_user.hashed_password,
    )

    if not password_valid:

        LoginBruteForceMiddleware.record_failure(client_ip)

        raise HTTPException(
            status_code=401,
            detail="Invalid username or password",
        )

    # --------------------------------------------------------
    # Clear failed attempts after successful login
    # --------------------------------------------------------

    LoginBruteForceMiddleware.clear_failures(client_ip)

    # --------------------------------------------------------
    # Generate access token
    # --------------------------------------------------------

    access_token = create_access_token(
        data={
            "sub": str(existing_user.id),
            "username": existing_user.username,
        }
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
    }


# ============================================================
# GOOGLE GMAIL OAUTH LOGIN
# ============================================================

@router.get("/google/login")
def google_login(
    current_user=Depends(get_current_user),
):
    """
    Generate a secure Google OAuth authorization URL.

    Only an authenticated EmailShieldAI user can initiate
    Gmail authorization.
    """

    try:

        authorization_url, _ = (
            gmail_oauth.create_authorization_url(
                user_id=current_user.id,
            )
        )

    except OAuthFlowCapacityError as exc:

        raise HTTPException(
            status_code=503,
            detail="Gmail authorization is temporarily unavailable",
            headers={
                "Retry-After": "60",
            },
        ) from exc

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail="Unable to start Google OAuth",
        ) from exc

    return {
        "message": "Google OAuth authorization URL generated",
        "authorization_url": authorization_url,
    }


# ============================================================
# GOOGLE GMAIL OAUTH CALLBACK
# ============================================================

@router.get("/google/callback")
def google_callback(
    code: str,
    state: str,
):
    """
    Complete Google OAuth using a validated, one-time state.

    The EmailShieldAI user ID is retrieved from the server-side
    OAuth flow record, never trusted from callback input.
    """

    # --------------------------------------------------------
    # Validate and consume OAuth state
    # --------------------------------------------------------

    try:

        credentials, user_id = gmail_oauth.exchange_code(
            code=code,
            state=state,
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail="Invalid or expired Google OAuth state",
        ) from exc

    except Exception as exc:

        raise HTTPException(
            status_code=400,
            detail="Failed to complete Google OAuth",
        ) from exc

    # --------------------------------------------------------
    # Find associated EmailShieldAI user
    # --------------------------------------------------------

    user = db.get_user_by_id(user_id)

    if user is None:

        raise HTTPException(
            status_code=400,
            detail="User not found",
        )

    # --------------------------------------------------------
    # Connect to Gmail API
    # --------------------------------------------------------

    try:

        gmail_service = build(
            "gmail",
            "v1",
            credentials=credentials,
        )

        profile = (
            gmail_service.users()
            .getProfile(userId="me")
            .execute()
        )

        email_address = profile["emailAddress"]

    except Exception as exc:

        raise HTTPException(
            status_code=400,
            detail="Failed to access Gmail account",
        ) from exc

    # --------------------------------------------------------
    # Save connected Gmail account
    # --------------------------------------------------------

    try:

        db.create_email_account(
            user_id=user.id,
            provider="gmail",
            email_address=email_address,
            access_token=credentials.token,
            refresh_token=credentials.refresh_token,
            token_expires_at=credentials.expiry,
        )

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail="Failed to save Gmail account",
        ) from exc

    # --------------------------------------------------------
    # OAuth success
    # --------------------------------------------------------

    return {
        "message": "Gmail account connected successfully",
        "email": email_address,
        "provider": "gmail",
    }
