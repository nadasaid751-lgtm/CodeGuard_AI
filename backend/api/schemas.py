"""Request bodies."""

import re

from pydantic import BaseModel, Field, field_validator

MAX_CODE_CHARS = 100_000


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=30)
    email: str = Field(max_length=120)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("username")
    @classmethod
    def _username(cls, v):
        v = v.strip()
        if not re.fullmatch(r"[A-Za-z0-9_.-]{3,30}", v):
            raise ValueError("Username can only use letters, numbers, dot, dash and underscore.")
        return v

    @field_validator("email")
    @classmethod
    def _email(cls, v):
        v = v.strip()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("Enter a valid email address.")
        return v


class LoginIn(BaseModel):
    identifier: str = Field(min_length=1, max_length=120)  # username or email
    password: str = Field(min_length=1, max_length=128)


class AnalyzeIn(BaseModel):
    code: str = Field(max_length=MAX_CODE_CHARS)
    filename: str | None = Field(default=None, max_length=120)
