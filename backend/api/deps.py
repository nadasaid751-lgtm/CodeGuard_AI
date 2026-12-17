"""Shared dependency: the logged-in user."""

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .db import connect
from .security import decode_token

_bearer = HTTPBearer(auto_error=False)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)):
    user_id = decode_token(creds.credentials) if creds else None

    if user_id is None:
        raise HTTPException(401, "Please sign in again.")

    with connect() as conn:
        row = conn.execute(
            """
            SELECT id, username, email
            FROM users
            WHERE id = %s
            """,
            (user_id,),
        ).fetchone()

    if row is None:
        raise HTTPException(401, "Please sign in again.")

    return row