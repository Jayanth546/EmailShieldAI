from pydantic import BaseModel, EmailStr, Field, field_validator


class UserRegister(BaseModel):
    username: str = Field(
        min_length=3,
        max_length=100,
    )
    email: EmailStr
    password: str = Field(
        min_length=12,
        max_length=128,
    )

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value):
        if isinstance(value, str):
            return value.strip()

        return value


class UserLogin(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(max_length=1024)


class Token(BaseModel):
    access_token: str
    token_type: str
