
import base64
import re
from html.parser import HTMLParser

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

from app.config import GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET
from app.database.db_service import DatabaseService

GMAIL_SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
MAX_URL_LENGTH = 2048


class EmailHTMLExtractor(HTMLParser):
    """Extract readable text and HTTP(S) destinations from HTML email."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text_parts = []
        self.urls = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() in {"a", "area"}:
            attributes = dict(attrs)
            href = attributes.get("href", "")

            if (
                href.lower().startswith(("http://", "https://"))
                and len(href) <= MAX_URL_LENGTH
            ):
                self.urls.append(href)

    def handle_data(self, data):
        if data.strip():
            self.text_parts.append(data.strip())

    def get_text(self):
        return re.sub(
            r"\s+",
            " ",
            " ".join(self.text_parts),
        ).strip()


class GmailService:

    def __init__(self):
        self.db = DatabaseService()

    # --------------------------------------------------
    # GMAIL AUTHENTICATION
    # --------------------------------------------------

    def get_gmail_service(self, user_id: int):
        accounts = self.db.get_email_accounts(user_id)

        if not accounts:
            raise ValueError("No Gmail account connected")

        account = max(
            accounts,
            key=lambda account: account.token_expires_at.timestamp()
            if account.token_expires_at
            else 0,
        )

        credentials = Credentials(
            token=account.access_token,
            refresh_token=account.refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=GOOGLE_CLIENT_ID,
            client_secret=GOOGLE_CLIENT_SECRET,
            scopes=GMAIL_SCOPES,
        )

        if credentials.expired and credentials.refresh_token:
            credentials.refresh(Request())

            # Persist refreshed credentials using encrypted database storage.
            self.db.create_email_account(
                user_id=user_id,
                provider=account.provider,
                email_address=account.email_address,
                access_token=credentials.token,
                refresh_token=credentials.refresh_token,
                token_expires_at=credentials.expiry,
            )

        return build(
            "gmail",
            "v1",
            credentials=credentials,
        )

    # --------------------------------------------------
    # PROFILE AND MESSAGE RETRIEVAL
    # --------------------------------------------------

    def get_profile(self, user_id: int):
        service = self.get_gmail_service(user_id)

        return service.users().getProfile(
            userId="me"
        ).execute()

    def list_messages(self, user_id: int, max_results: int = 10):
        service = self.get_gmail_service(user_id)

        response = service.users().messages().list(
            userId="me",
            maxResults=max_results,
        ).execute()

        return response.get("messages", [])

    def get_message(self, user_id: int, message_id: str):
        service = self.get_gmail_service(user_id)

        return service.users().messages().get(
            userId="me",
            id=message_id,
            format="full",
        ).execute()

    def get_message_summary(self, user_id: int, message_id: str) -> dict:
        message = self.get_message(user_id, message_id)

        payload = message.get("payload", {})
        headers = payload.get("headers", [])

        return {
            "id": message.get("id"),
            "thread_id": message.get("threadId"),
            "from": self._get_header(headers, "From"),
            "to": self._get_header(headers, "To"),
            "subject": self._get_header(headers, "Subject"),
            "date": self._get_header(headers, "Date"),
            "snippet": message.get("snippet", ""),
        }

    # --------------------------------------------------
    # BODY DECODING
    # --------------------------------------------------

    def _decode_body(self, data: str) -> str:
        if not data:
            return ""

        padding = "=" * (-len(data) % 4)

        try:
            decoded = base64.urlsafe_b64decode(data + padding)

            return decoded.decode(
                "utf-8",
                errors="replace",
            )
        except (ValueError, TypeError):
            return ""

    def _extract_payload_content(self, payload: dict):
        """
        Collect all plain-text and HTML MIME parts.

        Returns:
            body: Plain text or extracted HTML text.
            html: Original HTML content.
            html_urls: Link destinations found in HTML.
        """

        plain_parts = []
        html_parts = []

        def walk(part):
            mime_type = part.get("mimeType", "").lower()

            data = part.get(
                "body", {}
            ).get("data", "")

            if data:
                content = self._decode_body(data)

                if mime_type == "text/plain":
                    plain_parts.append(content)

                elif mime_type == "text/html":
                    html_parts.append(content)

            for child in part.get("parts", []):
                walk(child)

        walk(payload)

        plain_body = "\n".join(plain_parts).strip()
        html_content = "\n".join(html_parts).strip()

        html_extractor = EmailHTMLExtractor()

        if html_content:
            html_extractor.feed(html_content)
            html_extractor.close()

        html_text = html_extractor.get_text()

        # Prefer plain text, otherwise use extracted HTML text.
        body = plain_body or html_text

        return (
            body,
            html_content,
            html_extractor.urls,
        )

    def _extract_body(self, payload: dict) -> str:
        """Backward-compatible body extraction method."""
        body, _, _ = self._extract_payload_content(payload)
        return body

    # --------------------------------------------------
    # HEADER EXTRACTION
    # --------------------------------------------------

    def _get_header(
        self,
        headers: list[dict],
        name: str,
    ) -> str:

        name = name.lower()

        for header in headers:
            if header.get("name", "").lower() == name:
                return header.get("value", "")

        return ""

    # --------------------------------------------------
    # URL EXTRACTION
    # --------------------------------------------------

    def _extract_urls(self, text: str) -> list[str]:
        if not text:
            return []

        urls = re.findall(
            r'https?://[^\s<>"\']+',
            text,
        )

        cleaned_urls = []

        for url in urls:
            cleaned = url.rstrip(".,;:!?)]}")

            if len(cleaned) <= MAX_URL_LENGTH:
                cleaned_urls.append(cleaned)

        return list(dict.fromkeys(cleaned_urls))[:100]

    # --------------------------------------------------
    # ATTACHMENT EXTRACTION
    # --------------------------------------------------

    def _extract_attachments(self, payload: dict) -> list[str]:
        attachments = []

        def walk(part):
            filename = part.get("filename", "")

            if filename:
                attachments.append(filename)

            for child in part.get("parts", []):
                walk(child)

        walk(payload)

        return list(dict.fromkeys(attachments))[:50]

    # --------------------------------------------------
    # COMPLETE EMAIL PARSING
    # --------------------------------------------------

    def parse_message(self, message: dict) -> dict:
        payload = message.get("payload", {})
        headers = payload.get("headers", [])

        body, _html_content, html_urls = (
            self._extract_payload_content(payload)
        )

        text_urls = self._extract_urls(body)

        all_urls = list(
            dict.fromkeys(text_urls + html_urls)
        )[:100]

        authentication_results = self._get_header(
            headers,
            "Authentication-Results",
        )

        received_spf = self._get_header(
            headers,
            "Received-SPF",
        )

        dkim_signature = self._get_header(
            headers,
            "DKIM-Signature",
        )

        return {
            "from": self._get_header(headers, "From"),

            "message_id": self._get_header(
                headers,
                "Message-ID",
            ),

            "reply_to": self._get_header(
                headers,
                "Reply-To",
            ) or None,

            "authentication_results": (
                authentication_results or None
            ),

            "received_spf": received_spf or None,

            "dkim_signature": dkim_signature or None,

            "body": body,

            "urls": all_urls,

            "attachments": self._extract_attachments(payload),
        }
