import os

from google_auth_oauthlib.flow import Flow

from app.config import (
    GOOGLE_CLIENT_ID,
    GOOGLE_CLIENT_SECRET,
    GOOGLE_REDIRECT_URI,
    GMAIL_SCOPES,
)


class GmailOAuthService:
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

    def create_authorization_url(self, state: str):
        flow = Flow.from_client_config(
            self.client_config,
            scopes=GMAIL_SCOPES,
            redirect_uri=GOOGLE_REDIRECT_URI,
        )

        authorization_url, returned_state = flow.authorization_url(
            state=state,
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent",
        )

        # Store the PKCE verifier with the state.
        # For local development, this is kept in memory.
        self._flows = getattr(self, "_flows", {})
        self._flows[returned_state] = flow

        return authorization_url, returned_state

    def exchange_code(self, code: str, state: str):
        self._flows = getattr(self, "_flows", {})

        flow = self._flows.pop(state, None)

        if flow is None:
            raise ValueError("OAuth flow expired or state not found")

        flow.fetch_token(code=code)

        return flow.credentials
