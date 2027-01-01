
import pytest
from fastapi.testclient import TestClient

import app.middleware.security as security_module
from app.main import app
from app.middleware.security import (
    LOGIN_FAILURE_LIMIT,
    LOGIN_FAILURE_WINDOW,
    LoginBruteForceMiddleware,
)

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolate_login_attempts(monkeypatch):
    """Keep login tracking isolated between tests."""

    monkeypatch.setattr(
        LoginBruteForceMiddleware,
        "failed_attempts",
        {},
    )

    monkeypatch.setattr(
        LoginBruteForceMiddleware,
        "MAX_TRACKED_IPS",
        10000,
    )


def test_client_is_blocked_after_five_failures():
    client_ip = "192.0.2.1"

    for _ in range(LOGIN_FAILURE_LIMIT - 1):
        assert not LoginBruteForceMiddleware.is_blocked(client_ip)
        LoginBruteForceMiddleware.record_failure(client_ip)

    assert not LoginBruteForceMiddleware.is_blocked(client_ip)

    LoginBruteForceMiddleware.record_failure(client_ip)

    assert LoginBruteForceMiddleware.is_blocked(client_ip)


def test_expired_failures_are_removed(monkeypatch):
    clock = [100.0]

    monkeypatch.setattr(
        security_module.time,
        "monotonic",
        lambda: clock[0],
    )

    client_ip = "192.0.2.2"

    LoginBruteForceMiddleware.record_failure(client_ip)

    clock[0] += LOGIN_FAILURE_WINDOW + 1

    assert not LoginBruteForceMiddleware.is_blocked(client_ip)
    assert client_ip not in LoginBruteForceMiddleware.failed_attempts


def test_full_tracker_does_not_evict_active_clients(monkeypatch):
    monkeypatch.setattr(
        LoginBruteForceMiddleware,
        "MAX_TRACKED_IPS",
        2,
    )

    first_ip = "192.0.2.10"
    second_ip = "192.0.2.11"
    third_ip = "192.0.2.12"

    LoginBruteForceMiddleware.record_failure(first_ip)
    LoginBruteForceMiddleware.record_failure(second_ip)

    assert len(LoginBruteForceMiddleware.failed_attempts) == 2

    assert LoginBruteForceMiddleware.is_blocked(third_ip)

    LoginBruteForceMiddleware.record_failure(third_ip)

    assert first_ip in LoginBruteForceMiddleware.failed_attempts
    assert second_ip in LoginBruteForceMiddleware.failed_attempts
    assert third_ip not in LoginBruteForceMiddleware.failed_attempts

    assert len(LoginBruteForceMiddleware.failed_attempts) == 2


def test_expired_clients_are_pruned_when_capacity_is_reached(
    monkeypatch,
):
    clock = [100.0]

    monkeypatch.setattr(
        security_module.time,
        "monotonic",
        lambda: clock[0],
    )

    monkeypatch.setattr(
        LoginBruteForceMiddleware,
        "MAX_TRACKED_IPS",
        1,
    )

    old_ip = "192.0.2.20"
    new_ip = "192.0.2.21"

    LoginBruteForceMiddleware.record_failure(old_ip)

    assert old_ip in LoginBruteForceMiddleware.failed_attempts

    clock[0] += LOGIN_FAILURE_WINDOW + 1

    assert not LoginBruteForceMiddleware.is_blocked(new_ip)

    LoginBruteForceMiddleware.record_failure(new_ip)

    assert old_ip not in LoginBruteForceMiddleware.failed_attempts
    assert new_ip in LoginBruteForceMiddleware.failed_attempts

    assert len(LoginBruteForceMiddleware.failed_attempts) == 1


def test_successful_login_clears_failure_records():
    client_ip = "192.0.2.30"

    for _ in range(LOGIN_FAILURE_LIMIT):
        LoginBruteForceMiddleware.record_failure(client_ip)

    assert LoginBruteForceMiddleware.is_blocked(client_ip)

    LoginBruteForceMiddleware.clear_failures(client_ip)

    assert not LoginBruteForceMiddleware.is_blocked(client_ip)
    assert client_ip not in LoginBruteForceMiddleware.failed_attempts


def test_login_endpoint_returns_429_for_blocked_client():
    client_ip = "testclient"

    for _ in range(LOGIN_FAILURE_LIMIT):
        LoginBruteForceMiddleware.record_failure(client_ip)

    response = client.post(
        "/auth/login",
        json={
            "username": "unknown_test_user",
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 429
    assert response.headers["retry-after"] == str(
        LOGIN_FAILURE_WINDOW
    )
