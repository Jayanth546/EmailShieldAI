import pytest
from pydantic import ValidationError

from app.schemas.user_schema import UserLogin, UserRegister


def create_registration(
    password: str = "Password123!",
    username: str = "security_test_user",
) -> UserRegister:
    return UserRegister(
        username=username,
        email="security@example.com",
        password=password,
    )


def test_registration_accepts_minimum_12_character_password():
    user = create_registration()

    assert user.password == "Password123!"


def test_registration_rejects_short_password():
    with pytest.raises(ValidationError):
        create_registration(password="Password1!")


def test_registration_accepts_128_character_password():
    user = create_registration(password="A" * 128)

    assert len(user.password) == 128


def test_registration_rejects_password_longer_than_128_characters():
    with pytest.raises(ValidationError):
        create_registration(password="A" * 129)


def test_existing_login_schema_accepts_older_passwords():
    user = UserLogin(
        username="existing_user",
        password="OldPass1!",
    )

    assert user.password == "OldPass1!"


def test_registration_accepts_100_character_username():
    user = create_registration(username="a" * 100)

    assert len(user.username) == 100


def test_registration_rejects_username_longer_than_100_characters():
    with pytest.raises(ValidationError):
        create_registration(username="a" * 101)


def test_registration_rejects_username_shorter_than_3_characters():
    with pytest.raises(ValidationError):
        create_registration(username="ab")


def test_registration_strips_username_whitespace():
    user = create_registration(username="  jayanth_security  ")

    assert user.username == "jayanth_security"


def test_registration_rejects_whitespace_only_username():
    with pytest.raises(ValidationError):
        create_registration(username="     ")


def test_login_accepts_password_longer_than_registration_limit():
    user = UserLogin(
        username="existing_user",
        password="A" * 256,
    )

    assert len(user.password) == 256


def test_login_rejects_username_longer_than_100_characters():
    with pytest.raises(ValidationError):
        UserLogin(
            username="a" * 101,
            password="Password123!",
        )


def test_login_rejects_password_longer_than_1024_characters():
    with pytest.raises(ValidationError):
        UserLogin(
            username="existing_user",
            password="A" * 1025,
        )
