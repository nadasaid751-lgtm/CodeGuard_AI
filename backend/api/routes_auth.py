"""Authentication routes."""

from psycopg.errors import UniqueViolation
from fastapi import APIRouter, Depends, HTTPException

from .db import connect
from .deps import current_user
from .schemas import LoginIn, RegisterIn
from .security import create_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])

_DUMMY_HASH = hash_password("not-a-real-password")


def _session(user):
    return {
        "token": create_token(user["id"]),
        "user": {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
        },
    }


@router.post("/register", status_code=201)
def register(body: RegisterIn):
    try:
        with connect() as conn:
            row = conn.execute(
                """
                INSERT INTO users (username, email, password_hash)
                VALUES (%s, %s, %s)
                RETURNING id, username, email
                """,
                (body.username, body.email, hash_password(body.password)),
            ).fetchone()
    except UniqueViolation:
        raise HTTPException(
            409, "That username or email is already registered."
        )

    return _session(row)


@router.post("/login")
def login(body: LoginIn):
    ident = body.identifier.strip()

    with connect() as conn:
        row = conn.execute(
            """
            SELECT * FROM users
            WHERE LOWER(username) = LOWER(%s)
               OR LOWER(email) = LOWER(%s)
            """,
            (ident, ident),
        ).fetchone()

    ok = verify_password(
        body.password,
        row["password_hash"] if row else _DUMMY_HASH,
    )

    if not row or not ok:
        raise HTTPException(401, "Wrong username/email or password.")

    return _session(row)


@router.get("/me")
def me(user=Depends(current_user)):
    return user