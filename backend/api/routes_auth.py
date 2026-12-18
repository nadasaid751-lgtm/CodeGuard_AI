"""Authentication and Brevo email verification routes."""

from datetime import datetime, timedelta, timezone
import hmac

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from psycopg.errors import UniqueViolation

from utils.email_service import (
    EmailDeliveryError,
    MAX_OTP_ATTEMPTS,
    build_verification_url,
    generate_verification_material,
    get_resend_cooldown_seconds,
    get_resend_max_per_hour,
    hash_verification_otp,
    hash_verification_token,
    send_verification_email,
)

from .db import connect
from .deps import current_user
from .schemas import LoginIn, RegisterIn, ResendVerificationIn, VerifyEmailIn
from .security import create_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])

_DUMMY_HASH = hash_password("not-a-real-password")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value) -> datetime:
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _session(user):
    return {
        "token": create_token(user["id"]),
        "user": {
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "email_verified": bool(user.get("email_verified", False)),
        },
    }


def _issue_and_send_verification(conn, user: dict, base_url: str, language: str = "en"):
    mat = generate_verification_material(user["id"])
    conn.execute(
        """
        INSERT INTO email_verifications (user_id, token_hash, otp_hash, expires_at)
        VALUES (%s, %s, %s, %s)
        """,
        (user["id"], mat["token_hash"], mat["otp_hash"], mat["expires_at"]),
    )
    verify_url = build_verification_url(mat["raw_token"], fallback_base_url=base_url)
    send_verification_email(
        to_email=user["email"],
        username=user["username"],
        verify_url=verify_url,
        otp=mat["raw_otp"],
        language=language,
    )


@router.post("/register", status_code=201)
def register(body: RegisterIn, request: Request):
    base_url = str(request.base_url).rstrip("/")
    try:
        with connect() as conn:
            row = conn.execute(
                """
                INSERT INTO users (username, email, password_hash, email_verified)
                VALUES (%s, %s, %s, FALSE)
                RETURNING id, username, email, email_verified
                """,
                (body.username, body.email, hash_password(body.password)),
            ).fetchone()
            _issue_and_send_verification(conn, row, base_url, language=body.language)
    except UniqueViolation:
        raise HTTPException(
            409, "That username or email is already registered."
        )
    except EmailDeliveryError as err:
        raise HTTPException(status_code=err.status_code, detail=err.detail) from err

    return {
        "message": "Account created. Check your email to verify your address before signing in.",
        "verification_required": True,
        "email_sent": True,
        "user": {
            "id": row["id"],
            "username": row["username"],
            "email": row["email"],
            "email_verified": False,
        },
    }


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

    if not row["email_verified"]:
        return JSONResponse(
            status_code=403,
            content={
                "detail": "Please verify your email address before signing in.",
                "code": "EMAIL_NOT_VERIFIED",
                "email": row["email"],
            },
        )

    return _session(row)


@router.post("/verify-email")
def verify_email(body: VerifyEmailIn):
    if not body.token and not (body.email and body.otp):
        raise HTTPException(
            400,
            "Provide a verification token or both your email and verification code.",
        )

    now = _utc_now()

    with connect() as conn:
        if body.token:
            ver_row = conn.execute(
                """
                SELECT ev.*, u.email_verified
                FROM email_verifications ev
                JOIN users u ON u.id = ev.user_id
                WHERE ev.token_hash = %s
                """,
                (hash_verification_token(body.token),),
            ).fetchone()
            if not ver_row:
                raise HTTPException(400, "Invalid verification token.")
            if ver_row["used_at"] is not None:
                raise HTTPException(400, "This verification token has already been used.")
            if _as_utc(ver_row["expires_at"]) <= now:
                raise HTTPException(400, "This verification token has expired. Please request a new one.")
            target_user_id = ver_row["user_id"]
        else:
            user_row = conn.execute(
                """
                SELECT id, email_verified
                FROM users
                WHERE LOWER(email) = LOWER(%s)
                """,
                (body.email,),
            ).fetchone()
            if not user_row:
                raise HTTPException(400, "Invalid verification code or email.")
            if user_row["email_verified"]:
                raise HTTPException(400, "This email address is already verified.")

            ver_row = conn.execute(
                """
                SELECT *
                FROM email_verifications
                WHERE user_id = %s
                ORDER BY id DESC
                LIMIT 1
                """,
                (user_row["id"],),
            ).fetchone()
            if not ver_row:
                raise HTTPException(400, "No active verification code found. Please request a new one.")
            if ver_row["used_at"] is not None:
                raise HTTPException(400, "This verification code has already been used. Please request a new one.")
            if _as_utc(ver_row["expires_at"]) <= now:
                raise HTTPException(400, "This verification code has expired. Please request a new one.")
            if ver_row["attempts"] >= MAX_OTP_ATTEMPTS:
                conn.execute(
                    "UPDATE email_verifications SET used_at = %s WHERE id = %s",
                    (now, ver_row["id"]),
                )
                raise HTTPException(400, "Too many invalid attempts. Please request a new verification email.")

            expected_otp_hash = hash_verification_otp(
                user_row["id"], body.otp, ver_row["token_hash"]
            )
            if not hmac.compare_digest(expected_otp_hash, ver_row["otp_hash"]):
                next_attempts = ver_row["attempts"] + 1
                if next_attempts >= MAX_OTP_ATTEMPTS:
                    conn.execute(
                        "UPDATE email_verifications SET attempts = %s, used_at = %s WHERE id = %s",
                        (next_attempts, now, ver_row["id"]),
                    )
                else:
                    conn.execute(
                        "UPDATE email_verifications SET attempts = %s WHERE id = %s",
                        (next_attempts, ver_row["id"]),
                    )
                conn.commit()
                raise HTTPException(400, "Invalid verification code.")
            target_user_id = user_row["id"]

        conn.execute(
            """
            UPDATE email_verifications
            SET used_at = %s
            WHERE user_id = %s AND used_at IS NULL
            """,
            (now, target_user_id),
        )
        updated_user = conn.execute(
            """
            UPDATE users
            SET email_verified = TRUE,
                email_verified_at = %s
            WHERE id = %s
            RETURNING id, username, email, email_verified
            """,
            (now, target_user_id),
        ).fetchone()

    return {
        "verified": True,
        "message": "Email verified successfully. You can now sign in.",
        "user": dict(updated_user),
    }


@router.post("/resend-verification")
def resend_verification(body: ResendVerificationIn, request: Request):
    base_url = str(request.base_url).rstrip("/")
    now = _utc_now()
    cooldown = get_resend_cooldown_seconds()
    hourly_max = get_resend_max_per_hour()

    try:
        with connect() as conn:
            user = conn.execute(
                """
                SELECT id, username, email, email_verified
                FROM users
                WHERE LOWER(email) = LOWER(%s)
                   OR LOWER(username) = LOWER(%s)
                """,
                (body.identifier, body.identifier),
            ).fetchone()

            if not user:
                return {
                    "sent": True,
                    "message": "If an unverified account matches that address, a verification email has been sent.",
                }

            if user["email_verified"]:
                raise HTTPException(400, "This email address is already verified.")

            latest = conn.execute(
                """
                SELECT created_at
                FROM email_verifications
                WHERE user_id = %s
                ORDER BY id DESC
                LIMIT 1
                """,
                (user["id"],),
            ).fetchone()

            if latest and cooldown > 0:
                elapsed = (now - _as_utc(latest["created_at"])).total_seconds()
                if elapsed < cooldown:
                    wait_sec = max(1, int(cooldown - elapsed))
                    raise HTTPException(
                        429,
                        f"Please wait {wait_sec} seconds before requesting another verification email.",
                    )

            one_hour_ago = now - timedelta(hours=1)
            hourly_row = conn.execute(
                """
                SELECT COUNT(*) AS cnt
                FROM email_verifications
                WHERE user_id = %s AND created_at >= %s
                """,
                (user["id"], one_hour_ago),
            ).fetchone()

            if hourly_row and hourly_row["cnt"] >= hourly_max:
                raise HTTPException(
                    429,
                    "Too many verification email requests. Please try again later.",
                )

            conn.execute(
                """
                UPDATE email_verifications
                SET used_at = %s
                WHERE user_id = %s AND used_at IS NULL
                """,
                (now, user["id"]),
            )
            _issue_and_send_verification(conn, user, base_url, language=body.language)
    except EmailDeliveryError as err:
        raise HTTPException(status_code=err.status_code, detail=err.detail) from err

    return {
        "sent": True,
        "message": "A new verification email has been sent. Please check your inbox.",
    }


@router.get("/me")
def me(user=Depends(current_user)):
    return user
