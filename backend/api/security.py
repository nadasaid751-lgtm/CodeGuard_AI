"""Password hashing and JWT tokens."""

import hashlib
import hmac
import os
import secrets
import time

import jwt

from .db import data_dir

ALGORITHM = "HS256"
TOKEN_HOURS = int(os.environ.get("CODEGUARD_TOKEN_HOURS", "24"))
_ITERATIONS = 200_000


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), _ITERATIONS)
    return f"pbkdf2${_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iterations, salt, expected = stored.split("$")
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt), int(iterations))
        return hmac.compare_digest(digest.hex(), expected)
    except (ValueError, TypeError):
        return False


def _secret() -> str:
    """Secret from CODEGUARD_SECRET, else a random one saved in backend/data."""
    env = os.environ.get("CODEGUARD_SECRET")
    if env:
        return env
    path = os.path.join(data_dir(), "secret.key")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
    with open(path) as f:
        return f.read().strip()


def create_token(user_id: int) -> str:
    now = int(time.time())
    payload = {"sub": str(user_id), "iat": now, "exp": now + TOKEN_HOURS * 3600}
    return jwt.encode(payload, _secret(), algorithm=ALGORITHM)


def decode_token(token: str):
    """Return the user id, or None if the token is invalid or expired."""
    try:
        payload = jwt.decode(token, _secret(), algorithms=[ALGORITHM])
        return int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None
