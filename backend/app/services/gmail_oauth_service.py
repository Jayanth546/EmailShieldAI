import secrets
import time
from threading import Lock

from google_auth_oauthlib.flow import Flow

from app.config import (
    GMAIL_SCOPES,
    GOOGLE_CLIENT_ID,
    GOOGLE_CLIENT_SECRET,
    GOOGLE_REDIRECT_URI,
)


class OAuthFlowCapacityError(RuntimeError):
    """Raised when the pending OAuth flow store reaches capacity."""


class GmailOAuthService:
    STATE_TTL_SECONDS = 600
    MAX_PENDING_FLOWS = 1000

    def __init__(self):
        self.client_config = {
            "web": {
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": [GOOGLE_REDIRECT_URI],
            }
        }

        # state -> flow, user_id, creation time
        self._flows = {}
        self._lock = Lock()

    def create_authorization_url(self, user_id: int):
        flow = Flow.from_client_config(
            self.client_config,
            scopes=GMAIL_SCOPES,
            redirect_uri=GOOGLE_REDIRECT_URI,
        )

        state = secrets.token_urlsafe(32)

        authorization_url, returned_state = flow.authorization_url(
            state=state,
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",
        )

        if returned_state != state:
            raise ValueError("OAuth state mismatch")

        now = time.monotonic()

        with self._lock:
            # Remove expired flows before checking capacity.
            self._flows = {
                key: value
                for key, value in self._flows.items()
                if now - value["created_at"] < self.STATE_TTL_SECONDS
            }

            if len(self._flows) >= self.MAX_PENDING_FLOWS:
                raise OAuthFlowCapacityError(
                    "Pending OAuth flow capacity reached."
                )

            self._flows[state] = {
                "flow": flow,
                "user_id": user_id,
                "created_at": now,
            }

        return authorization_url, state

    def exchange_code(self, code: str, state: str):
        now = time.monotonic()

        with self._lock:
            stored = self._flows.pop(state, None)

        if stored is None:
            raise ValueError(
                "Invalid, expired, or already-used OAuth state"
            )

        if now - stored["created_at"] >= self.STATE_TTL_SECONDS:
            raise ValueError("OAuth state has expired")

        flow = stored["flow"]
        flow.fetch_token(code=code)

        return flow.credentials, stored["user_id"]
