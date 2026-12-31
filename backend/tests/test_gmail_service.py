from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import Mock

import app.services.gmail_service as gmail_service_module
from app.services.gmail_service import (
    EmailHTMLExtractor,
    GmailService,
)


def make_url(length):
    prefix = "https://example.com/"
    return prefix + ("a" * (length - len(prefix)))


def test_extract_normal_url():
    service = GmailService()

    result = service._extract_urls(
        "Visit https://example.com/security"
    )

    assert result == ["https://example.com/security"]


def test_extract_urls_removes_duplicates():
    service = GmailService()

    result = service._extract_urls(
        "https://example.com https://example.com"
    )

    assert result == ["https://example.com"]


def test_extract_url_at_maximum_length():
    service = GmailService()
    url = make_url(2048)

    result = service._extract_urls(url)

    assert result == [url]
    assert len(result[0]) == 2048


def test_extract_url_over_maximum_length():
    service = GmailService()
    url = make_url(2049)

    result = service._extract_urls(url)

    assert result == []


def test_html_extractor_accepts_normal_url():
    extractor = EmailHTMLExtractor()

    extractor.feed(
        '<a href="https://example.com/security">Open</a>'
    )

    assert extractor.urls == [
        "https://example.com/security"
    ]


def test_html_extractor_rejects_oversized_url():
    extractor = EmailHTMLExtractor()
    url = make_url(2049)

    extractor.feed(
        f'<a href="{url}">Open</a>'
    )

    assert extractor.urls == []


def test_expired_gmail_credentials_are_refreshed_and_saved(
    monkeypatch,
):
    service = GmailService()
    service.db = Mock()

    expiry = datetime.now(UTC)

    account = SimpleNamespace(
        access_token="old-access-token",
        refresh_token="existing-refresh-token",
        token_expires_at=None,
        provider="gmail",
        email_address="user@example.com",
    )

    service.db.get_email_accounts.return_value = [account]

    credentials = Mock()
    credentials.expired = True
    credentials.refresh_token = "existing-refresh-token"
    credentials.token = "new-access-token"
    credentials.expiry = expiry

    monkeypatch.setattr(
        gmail_service_module,
        "Credentials",
        Mock(return_value=credentials),
    )

    monkeypatch.setattr(
        gmail_service_module,
        "Request",
        Mock(),
    )

    build_mock = Mock(return_value="gmail-service")
    monkeypatch.setattr(
        gmail_service_module,
        "build",
        build_mock,
    )

    result = service.get_gmail_service(user_id=1)

    credentials.refresh.assert_called_once()

    service.db.create_email_account.assert_called_once_with(
        user_id=1,
        provider="gmail",
        email_address="user@example.com",
        access_token="new-access-token",
        refresh_token="existing-refresh-token",
        token_expires_at=expiry,
    )

    assert result == "gmail-service"
    build_mock.assert_called_once()


def test_valid_gmail_credentials_are_not_refreshed(
    monkeypatch,
):
    service = GmailService()
    service.db = Mock()

    account = SimpleNamespace(
        access_token="valid-access-token",
        refresh_token="existing-refresh-token",
        token_expires_at=None,
        provider="gmail",
        email_address="user@example.com",
    )

    service.db.get_email_accounts.return_value = [account]

    credentials = Mock()
    credentials.expired = False
    credentials.refresh_token = "existing-refresh-token"

    monkeypatch.setattr(
        gmail_service_module,
        "Credentials",
        Mock(return_value=credentials),
    )

    build_mock = Mock(return_value="gmail-service")
    monkeypatch.setattr(
        gmail_service_module,
        "build",
        build_mock,
    )

    result = service.get_gmail_service(user_id=1)

    credentials.refresh.assert_not_called()
    service.db.create_email_account.assert_not_called()

    assert result == "gmail-service"
    build_mock.assert_called_once()
