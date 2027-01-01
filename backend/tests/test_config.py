import pytest
from cryptography.fernet import Fernet

from app import config


@pytest.fixture
def valid_settings(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "APP_ENV", "test")
    monkeypatch.setattr(config, "JWT_SECRET_KEY", "a" * 64)
    monkeypatch.setattr(config, "JWT_ALGORITHM", "HS256")
    monkeypatch.setattr(config, "ACCESS_TOKEN_EXPIRE_MINUTES", 30)

    monkeypatch.setattr(
        config,
        "FERNET_KEY",
        Fernet.generate_key().decode("utf-8"),
    )

    monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", "")
    monkeypatch.setattr(config, "GOOGLE_CLIENT_SECRET", "")

    monkeypatch.setattr(
        config,
        "GOOGLE_REDIRECT_URI",
        "http://localhost:8000/auth/google/callback",
    )

    monkeypatch.setattr(
        config,
        "REPORTS_DIR",
        tmp_path / "reports",
    )


def test_valid_configuration_passes(valid_settings):
    config.validate_settings()


def test_short_jwt_secret_is_rejected(valid_settings, monkeypatch):
    monkeypatch.setattr(config, "JWT_SECRET_KEY", "too-short")

    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        config.validate_settings()


def test_invalid_fernet_key_is_rejected(valid_settings, monkeypatch):
    monkeypatch.setattr(config, "FERNET_KEY", "invalid-fernet-key")

    with pytest.raises(RuntimeError, match="FERNET_KEY"):
        config.validate_settings()


def test_partial_google_oauth_configuration_is_rejected(
    valid_settings,
    monkeypatch,
):
    monkeypatch.setattr(
        config,
        "GOOGLE_CLIENT_ID",
        "test-client-id",
    )

    with pytest.raises(RuntimeError, match="must both be configured"):
        config.validate_settings()


def test_production_requires_https_oauth_redirect(
    valid_settings,
    monkeypatch,
):
    monkeypatch.setattr(config, "APP_ENV", "production")
    monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", "test-client-id")
    monkeypatch.setattr(
        config,
        "GOOGLE_CLIENT_SECRET",
        "test-client-secret",
    )

    with pytest.raises(RuntimeError, match="requires an HTTPS"):
        config.validate_settings()


def test_nonpositive_token_expiration_is_rejected(
    valid_settings,
    monkeypatch,
):
    monkeypatch.setattr(config, "ACCESS_TOKEN_EXPIRE_MINUTES", 0)

    with pytest.raises(RuntimeError, match="must be greater than zero"):
        config.validate_settings()


def test_unsupported_jwt_algorithm_is_rejected(
    valid_settings,
    monkeypatch,
):
    monkeypatch.setattr(config, "JWT_ALGORITHM", "none")

    with pytest.raises(RuntimeError, match="must be HS256"):
        config.validate_settings()


def test_unknown_application_environment_is_rejected(
    valid_settings,
    monkeypatch,
):
    monkeypatch.setattr(config, "APP_ENV", "unknown")

    with pytest.raises(RuntimeError, match="APP_ENV"):
        config.validate_settings()


def test_production_rejects_http_cors_origins(
    valid_settings,
    monkeypatch,
):
    monkeypatch.setattr(config, "APP_ENV", "production")

    monkeypatch.setattr(
        config,
        "ALLOWED_HOSTS_ENV",
        "api.example.com",
    )

    monkeypatch.setattr(
        config,
        "ALLOWED_HOSTS",
        ["api.example.com"],
    )

    monkeypatch.setattr(
        config,
        "CORS_ALLOWED_ORIGINS",
        ["http://frontend.example.com"],
    )

    with pytest.raises(
        RuntimeError,
        match="Production CORS_ALLOWED_ORIGINS entries must use HTTPS",
    ):
        config.validate_settings()


def test_production_accepts_https_cors_origins(
    valid_settings,
    monkeypatch,
):
    monkeypatch.setattr(config, "APP_ENV", "production")

    monkeypatch.setattr(
        config,
        "ALLOWED_HOSTS_ENV",
        "api.example.com",
    )

    monkeypatch.setattr(
        config,
        "ALLOWED_HOSTS",
        ["api.example.com"],
    )

    monkeypatch.setattr(
        config,
        "CORS_ALLOWED_ORIGINS",
        ["https://frontend.example.com"],
    )

    config.validate_settings()
