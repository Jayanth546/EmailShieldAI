
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.api import auth_routes
from app.api.gmail_routes import (
    analysis_service,
    gmail_service,
)
from app.auth.dependencies import get_current_user
from app.main import app
from app.services.gmail_oauth_service import OAuthFlowCapacityError

client = TestClient(app)


def fake_analysis():
    return {
        "risk": {
            "total_score": 15,
        },
        "risk_level": "Safe",
        "spam": {
            "label": "ham",
            "spam_probability": 0.10,
        },
        "report_id": 123,
    }


def test_dashboard_continues_when_one_email_fails():
    user = SimpleNamespace(id=1)

    messages = [
        {"id": "email_1"},
        {"id": "email_2"},
        {"id": "email_3"},
    ]

    def fake_get_message(user_id, message_id):
        if message_id == "email_2":
            raise ValueError("Simulated email retrieval failure")

        return {
            "id": message_id,
            "threadId": f"thread_{message_id}",
            "snippet": "Test email",
            "payload": {
                "headers": [
                    {"name": "Subject", "value": "Test subject"},
                    {"name": "Date", "value": "Wed, 31 Dec 2026"},
                ]
            },
        }

    def fake_parse_message(message):
        return {
            "from": "sender@example.com",
            "body": "Hello",
            "urls": [],
            "attachments": [],
        }

    app.dependency_overrides[get_current_user] = lambda: user

    try:
        with (
            patch.object(
                gmail_service,
                "list_messages",
                return_value=messages,
            ),
            patch.object(
                gmail_service,
                "get_message",
                side_effect=fake_get_message,
            ),
            patch.object(
                gmail_service,
                "parse_message",
                side_effect=fake_parse_message,
            ),
            patch.object(
                gmail_service,
                "_get_header",
                side_effect=lambda headers, name: next(
                    (
                        header["value"]
                        for header in headers
                        if header["name"].lower() == name.lower()
                    ),
                    None,
                ),
            ),
            patch.object(
                gmail_service,
                "get_profile",
                return_value={
                    "emailAddress": "test@example.com"
                },
            ),
            patch.object(
                analysis_service,
                "analyze",
                return_value=fake_analysis(),
            ),
        ):
            response = client.get("/gmail/dashboard")

    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200

    data = response.json()

    assert data["count"] == 2
    assert data["failed_count"] == 1
    assert len(data["messages"]) == 2

    returned_ids = [
        message["id"]
        for message in data["messages"]
    ]

    assert "email_1" in returned_ids
    assert "email_2" not in returned_ids
    assert "email_3" in returned_ids

def test_google_login_returns_503_when_oauth_capacity_is_full(
    monkeypatch,
):
    user = SimpleNamespace(id=1)

    def raise_capacity_error(user_id):
        raise OAuthFlowCapacityError("Pending flow capacity reached")

    monkeypatch.setattr(
        auth_routes.gmail_oauth,
        "create_authorization_url",
        raise_capacity_error,
    )

    app.dependency_overrides[get_current_user] = lambda: user

    try:
        response = client.get("/auth/google/login")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.headers["retry-after"] == "60"
    assert response.json()["detail"] == (
        "Gmail authorization is temporarily unavailable"
    )
