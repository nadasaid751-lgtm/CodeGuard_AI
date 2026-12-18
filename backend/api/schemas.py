"""Request bodies."""

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

MAX_CODE_CHARS = 100_000
MAX_CHAT_MSG_CHARS = 12_000
MAX_CHAT_HISTORY = 30


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=30)
    email: str = Field(max_length=120)
    password: str = Field(min_length=8, max_length=128)
    language: Literal["en", "ar"] = "en"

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


class VerifyEmailIn(BaseModel):
    token: str | None = Field(default=None, max_length=512)
    email: str | None = Field(default=None, max_length=120)
    otp: str | None = Field(default=None, max_length=12)

    @field_validator("token", "email", "otp")
    @classmethod
    def _strip_optional(cls, v):
        if v is None:
            return None
        v = v.strip()
        return v or None


class ResendVerificationIn(BaseModel):
    identifier: str = Field(min_length=1, max_length=120)
    language: Literal["en", "ar"] = "en"

    @field_validator("identifier")
    @classmethod
    def _strip_ident(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Enter your username or email address.")
        return v


class AnalyzeIn(BaseModel):
    code: str = Field(max_length=MAX_CODE_CHARS)
    filename: str | None = Field(default=None, max_length=120)
    save_to_history: bool = True


class FixIssueIn(BaseModel):
    section: str | None = Field(default=None, max_length=40)
    line: int | str | None = None
    severity: str | None = Field(default=None, max_length=40)
    issue: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    suggestion: str | None = Field(default=None, max_length=2000)


class FixIn(BaseModel):
    code: str = Field(max_length=MAX_CODE_CHARS)
    issues: list[FixIssueIn] | None = Field(default=None, max_length=200)
    language: Literal["en", "ar"] = "en"


class ChatMessageIn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_CHAT_MSG_CHARS)

    @field_validator("content")
    @classmethod
    def _non_blank(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Message content cannot be empty.")
        return v


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=MAX_CHAT_MSG_CHARS)
    history: list[ChatMessageIn] = Field(default_factory=list, max_length=MAX_CHAT_HISTORY)
    language: Literal["en", "ar"] = "en"

    @field_validator("message")
    @classmethod
    def _non_blank_msg(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Enter a message before sending.")
        return v
