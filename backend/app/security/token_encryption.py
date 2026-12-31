from cryptography.fernet import Fernet, InvalidToken

from app.config import FERNET_KEY


ENCRYPTED_PREFIX = "enc:v1:"


def _get_fernet():
    if not FERNET_KEY:
        raise RuntimeError(
            "FERNET_KEY is not configured. "
            "Add it to backend/.env."
        )

    try:
        return Fernet(FERNET_KEY.encode("utf-8"))
    except (TypeError, ValueError) as exc:
        raise RuntimeError(
            "FERNET_KEY is invalid. Generate a valid Fernet key."
        ) from exc


def encrypt_token(token):
    if token is None or token == "":
        return token

    if not isinstance(token, str):
        raise TypeError("Token must be a string.")

    if token.startswith(ENCRYPTED_PREFIX):
        return token

    encrypted = _get_fernet().encrypt(
        token.encode("utf-8")
    ).decode("utf-8")

    return ENCRYPTED_PREFIX + encrypted


def decrypt_token(token):
    if token is None or token == "":
        return token

    if not isinstance(token, str):
        raise TypeError("Token must be a string.")

    if not token.startswith(ENCRYPTED_PREFIX):
        return token

    encrypted_value = token[len(ENCRYPTED_PREFIX):]

    try:
        decrypted = _get_fernet().decrypt(
            encrypted_value.encode("utf-8")
        )
        return decrypted.decode("utf-8")

    except (InvalidToken, UnicodeDecodeError) as exc:
        raise RuntimeError(
            "Unable to decrypt Gmail token. "
            "Check that FERNET_KEY matches the encryption key."
        ) from exc
