from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient

from app.auth.security import ALGORITHM, JWT_SECRET_KEY
from app.main import app

client = TestClient(app)


def create_test_token(payload):
    return jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=ALGORITHM,
    )


def test_jwt_without_exp_claim_is_rejected():
    token = create_test_token({
        "sub": "1",
    })

    response = client.get(
        "/reports",
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Could not validate credentials"
    )


def test_jwt_without_sub_claim_is_rejected():
    token = create_test_token({
        "exp": datetime.now(UTC) + timedelta(minutes=5),
    })

    response = client.get(
        "/reports",
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Could not validate credentials"
    )


def test_jwt_with_expired_token_is_rejected():
    token = create_test_token({
        "sub": "1",
        "exp": datetime.now(UTC) - timedelta(minutes=5),
    })

    response = client.get(
        "/reports",
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Could not validate credentials"
    )


def test_jwt_with_non_numeric_subject_is_rejected():
    token = create_test_token({
        "sub": "invalid-user-id",
        "exp": datetime.now(UTC) + timedelta(minutes=5),
    })

    response = client.get(
        "/reports",
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Could not validate credentials"
    )
