from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_allowed_host_is_accepted():
    response = client.get(
        "/health",
        headers={"Host": "localhost"},
    )

    assert response.status_code == 200


def test_untrusted_host_is_rejected():
    response = client.get(
        "/health",
        headers={"Host": "attacker.example"},
    )

    assert response.status_code == 400


def test_allowed_cors_origin_preflight():
    response = client.options(
        "/analyze",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": (
                "authorization,content-type"
            ),
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == (
        "http://localhost:5173"
    )


def test_untrusted_cors_origin_preflight_is_rejected():
    response = client.options(
        "/analyze",
        headers={
            "Origin": "https://attacker.example",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 400


def test_untrusted_origin_receives_no_cors_permission():
    response = client.get(
        "/health",
        headers={
            "Origin": "https://attacker.example",
        },
    )

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_security_headers_are_present():
    response = client.get(
        "/health",
        headers={"Host": "localhost"},
    )

    assert response.status_code == 200
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
