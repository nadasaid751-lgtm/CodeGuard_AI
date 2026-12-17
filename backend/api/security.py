
"""Password hashing and JWT tokens."""

import hashlib
import hmac
import os
import secrets
import time
from pathlib import Path

import jwt

from .db import BACKEND_DIR

ALGORITHM = "HS256"
TOKEN_HOURS = int(os.environ.get("CODEGUARD_TOKEN_HOURS", "24"))
_ITERATIONS = 200_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), _ITERATIONS
    )
    return f"pbkdf2${_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iterations, salt, expected = stored.split("$")
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt), int(iterations)
        )
        return hmac.compare_digest(digest.hex(), expected)
    except (ValueError, TypeError):
        return False


def _secret() -> str:
    """Read the JWT secret from environment or local development file."""
    env = os.environ.get("CODEGUARD_SECRET")
    if env:
        return env

    path = Path(BACKEND_DIR) / "data" / "secret.key"
    path.parent.mkdir(parents=True, exist_ok=True)

    if not path.exists():
        path.write_text(secrets.token_hex(32))

    return path.read_text().strip()


def create_token(user_id: int) -> str:
    now = int(time.time())
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + TOKEN_HOURS * 3600,
    }
    return jwt.encode(payload, _secret(), algorithm=ALGORITHM)


def decode_token(token: str):
    """Return the user id, or None if the token is invalid or expired."""
    try:
        payload = jwt.decode(token, _secret(), algorithms=[ALGORITHM])
        return int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
