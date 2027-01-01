import pytest
from pydantic import ValidationError

from app.schemas.user_schema import UserLogin, UserRegister


def create_registration(password: str) -> UserRegister:
    return UserRegister(
        username="security_test_user",
        email="security@example.com",
        password=password,
    )


def test_registration_accepts_minimum_12_character_password():
    user = create_registration("Password123!")

    assert user.password == "Password123!"


def test_registration_rejects_password_shorter_than_12_characters():
    with pytest.raises(ValidationError):
        create_registration("Password1!")


def test_registration_accepts_128_character_password():
    password = "A" * 128

    user = create_registration(password)

    assert len(user.password) == 128


def test_registration_rejects_password_longer_than_128_characters():
    with pytest.raises(ValidationError):
        create_registration("A" * 129)


def test_existing_login_schema_accepts_older_passwords():
    # Existing users should not be locked out by the new
    # registration-only password length requirement.
    user = UserLogin(
        username="existing_user",
        password="OldPass1!",
    )

    assert user.password == "OldPass1!"
