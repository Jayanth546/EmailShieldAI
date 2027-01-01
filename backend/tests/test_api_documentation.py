from fastapi.testclient import TestClient

from app.main import create_app

DOCUMENTATION_ENDPOINTS = (
    "/docs",
    "/redoc",
    "/openapi.json",
)


def test_api_documentation_is_available_in_development():
    client = TestClient(
        create_app(app_env="development")
    )

    for endpoint in DOCUMENTATION_ENDPOINTS:
        response = client.get(endpoint)
        assert response.status_code == 200, endpoint


def test_api_documentation_is_disabled_in_production():
    client = TestClient(
        create_app(app_env="production")
    )

    for endpoint in DOCUMENTATION_ENDPOINTS:
        response = client.get(endpoint)
        assert response.status_code == 404, endpoint

    # Disabling documentation must not disable the actual API.
    response = client.get("/health")
    assert response.status_code == 200
