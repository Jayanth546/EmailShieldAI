import pytest
from cryptography.fernet import Fernet

from app.security.token_encryption import (
    ENCRYPTED_PREFIX,
    decrypt_token,
    encrypt_token,
)


def test_encrypt_token():
    token = "test-access-token"

    encrypted = encrypt_token(token)

    assert encrypted != token
    assert encrypted.startswith(ENCRYPTED_PREFIX)


def test_decrypt_token():
    token = "test-access-token"

    encrypted = encrypt_token(token)
    decrypted = decrypt_token(encrypted)

    assert decrypted == token


def test_encrypt_token_does_not_double_encrypt():
    token = "test-access-token"

    encrypted = encrypt_token(token)
    encrypted_again = encrypt_token(encrypted)

    assert encrypted_again == encrypted


def test_decrypt_plaintext_token():
    token = "legacy-plaintext-token"

    assert decrypt_token(token) == token


def test_none_token():
    assert encrypt_token(None) is None
    assert decrypt_token(None) is None


def test_empty_token():
    assert encrypt_token("") == ""
    assert decrypt_token("") == ""


def test_invalid_encrypted_token():
    with pytest.raises(RuntimeError):
        decrypt_token(ENCRYPTED_PREFIX + "invalid-token")


def test_wrong_encryption_key(monkeypatch):
    import app.security.token_encryption as encryption

    original = "test-access-token"
    encrypted = encrypt_token(original)

    wrong_key = Fernet.generate_key().decode()

    monkeypatch.setattr(
        encryption,
        "FERNET_KEY",
        wrong_key,
    )

    with pytest.raises(RuntimeError):
        decrypt_token(encrypted)
