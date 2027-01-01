import base64

import pytest

from app.services.gmail_service import (
    MAX_ENCODED_BODY_BYTES,
    MAX_MIME_DEPTH,
    MAX_MIME_PARTS,
    GmailService,
)


def test_normal_mime_message_is_processed():
    service = GmailService()

    encoded_body = base64.urlsafe_b64encode(
        b"Hello, this is a test email."
    ).decode("ascii")

    payload = {
        "mimeType": "text/plain",
        "body": {
            "data": encoded_body,
        },
    }

    body, html, urls = service._extract_payload_content(
        payload
    )

    assert body == "Hello, this is a test email."
    assert html == ""
    assert urls == []


def test_too_many_mime_parts_are_rejected():
    service = GmailService()

    payload = {
        "mimeType": "multipart/mixed",
        "parts": [
            {
                "mimeType": "text/plain",
                "body": {},
            }
            for _ in range(MAX_MIME_PARTS)
        ],
    }

    with pytest.raises(ValueError, match="too many MIME parts"):
        service._extract_payload_content(payload)


def test_excessive_mime_nesting_is_rejected():
    service = GmailService()

    payload = {
        "mimeType": "multipart/mixed",
        "parts": [],
    }

    current = payload

    for _ in range(MAX_MIME_DEPTH + 1):
        child = {
            "mimeType": "multipart/mixed",
            "parts": [],
        }

        current["parts"].append(child)
        current = child

    with pytest.raises(ValueError, match="nesting"):
        service._extract_payload_content(payload)


def test_oversized_encoded_body_is_rejected():
    service = GmailService()

    payload = {
        "mimeType": "text/plain",
        "body": {
            "data": "A" * (MAX_ENCODED_BODY_BYTES + 1),
        },
    }

    with pytest.raises(ValueError, match="maximum allowed size"):
        service._extract_payload_content(payload)


def test_decoded_body_limit_is_enforced():
    service = GmailService()

    payload = {
        "mimeType": "text/plain",
        "body": {
            "data": "A" * MAX_ENCODED_BODY_BYTES,
        },
    }

    with pytest.raises(ValueError, match="decoded body"):
        service._extract_payload_content(payload)
