"""
Brevo (formerly Sendinblue) transactional email service for email verification.

Reads configuration from environment variables or the project-root .env file:
- BREVO_API_KEY
- BREVO_SENDER_EMAIL
- BREVO_SENDER_NAME (default: CodeGuard AI)
- APP_BASE_URL (optional fallback when request base URL is not passed)
- EMAIL_VERIFY_EXPIRE_MINUTES (default: 30)
- EMAIL_RESEND_COOLDOWN_SECONDS (default: 60)
- EMAIL_RESEND_MAX_PER_HOUR (default: 5)
"""

from datetime import datetime, timedelta, timezone
import hashlib
import html
import os
import secrets
from urllib.parse import urlencode

import httpx

BREVO_EMAIL_URL = "https://api.brevo.com/v3/smtp/email"
REQUEST_TIMEOUT_SECONDS = 15.0
DEFAULT_EXPIRE_MINUTES = 30
DEFAULT_RESEND_COOLDOWN_SECONDS = 60
DEFAULT_RESEND_MAX_PER_HOUR = 5
MAX_OTP_ATTEMPTS = 5

_PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
_DOTENV_PATH = os.path.join(_PROJECT_ROOT, ".env")


class EmailDeliveryError(Exception):
    """Safe, user-facing error raised when verification email delivery fails."""

    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _read_dotenv_var(var_name: str) -> str:
    if not os.path.isfile(_DOTENV_PATH):
        return ""
    try:
        with open(_DOTENV_PATH, encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                if key.strip() == var_name:
                    return value.strip().strip('"').strip("'")
    except OSError:
        return ""
    return ""


def _get_env(var_name: str, default: str = "") -> str:
    val = (os.environ.get(var_name) or "").strip()
    if not val:
        val = _read_dotenv_var(var_name)
    return val or default


def get_brevo_config() -> dict:
    return {
        "api_key": _get_env("BREVO_API_KEY"),
        "sender_email": _get_env("BREVO_SENDER_EMAIL"),
        "sender_name": _get_env("BREVO_SENDER_NAME", "CodeGuard AI"),
        "app_base_url": _get_env("APP_BASE_URL").rstrip("/"),
    }


def get_expire_minutes() -> int:
    try:
        val = int(_get_env("EMAIL_VERIFY_EXPIRE_MINUTES", str(DEFAULT_EXPIRE_MINUTES)))
        return max(1, val)
    except ValueError:
        return DEFAULT_EXPIRE_MINUTES


def get_resend_cooldown_seconds() -> int:
    try:
        val = int(_get_env("EMAIL_RESEND_COOLDOWN_SECONDS", str(DEFAULT_RESEND_COOLDOWN_SECONDS)))
        return max(0, val)
    except ValueError:
        return DEFAULT_RESEND_COOLDOWN_SECONDS


def get_resend_max_per_hour() -> int:
    try:
        val = int(_get_env("EMAIL_RESEND_MAX_PER_HOUR", str(DEFAULT_RESEND_MAX_PER_HOUR)))
        return max(1, val)
    except ValueError:
        return DEFAULT_RESEND_MAX_PER_HOUR


def hash_verification_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def hash_verification_otp(user_id: int, raw_otp: str, token_hash: str) -> str:
    return hashlib.sha256(f"{user_id}:{raw_otp}:{token_hash}".encode("utf-8")).hexdigest()


def generate_verification_material(user_id: int) -> dict:
    """Create a cryptographically secure single-use token, 6-digit OTP, and expiry."""
    raw_token = secrets.token_urlsafe(32)
    raw_otp = f"{secrets.randbelow(1_000_000):06d}"
    token_hash = hash_verification_token(raw_token)
    otp_hash = hash_verification_otp(user_id, raw_otp, token_hash)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=get_expire_minutes())
    return {
        "raw_token": raw_token,
        "raw_otp": raw_otp,
        "token_hash": token_hash,
        "otp_hash": otp_hash,
        "expires_at": expires_at,
    }


def build_verification_url(raw_token: str, fallback_base_url: str = "") -> str:
    cfg = get_brevo_config()
    base = cfg["app_base_url"] or fallback_base_url.rstrip("/") or "http://127.0.0.1:8000"
    query = urlencode({"verify_token": raw_token})
    return f"{base}/index.html?{query}"


def send_verification_email(
    *,
    to_email: str,
    username: str,
    verify_url: str,
    otp: str,
    language: str = "en",
) -> dict:
    """Send a verification email using Brevo's official Transactional Email API v3."""
    cfg = get_brevo_config()
    if not cfg["api_key"] or not cfg["sender_email"]:
        raise EmailDeliveryError(
            503,
            "Email verification service is not configured. Set BREVO_API_KEY and BREVO_SENDER_EMAIL.",
        )

    expire_minutes = get_expire_minutes()
    safe_user = html.escape(username)
    safe_url = html.escape(verify_url, quote=True)
    safe_otp = html.escape(otp)

    if language == "ar":
        subject = "تأكيد البريد الإلكتروني - CodeGuard AI"
        html_content = (
            '<div dir="rtl" style="font-family:Segoe UI,Tahoma,sans-serif;max-width:560px;margin:0 auto;'
            'padding:24px;background:#F6F2FB;color:#1F0C3D;border-radius:12px;">'
            '<h2 style="color:#4A2088;margin-top:0;">مرحبًا بك في CodeGuard AI</h2>'
            f"<p>أهلًا <strong>{safe_user}</strong>،</p>"
            "<p>يرجى تأكيد بريدك الإلكتروني لتفعيل حسابك والوصول إلى ميزات التحليل والمساعد الذكي.</p>"
            f'<p style="margin:24px 0;"><a href="{safe_url}" '
            'style="display:inline-block;background:#4A2088;color:#FFFFFF;text-decoration:none;'
            'padding:12px 22px;border-radius:8px;font-weight:700;">تأكيد البريد الإلكتروني</a></p>'
            f"<p>أو أدخل رمز التحقق التالي داخل صفحة الدخول (صالح لمدة {expire_minutes} دقيقة):</p>"
            f'<div style="font-size:24px;font-weight:800;letter-spacing:6px;background:#FFFFFF;'
            f'border:1px solid #E2D9EE;border-radius:8px;padding:12px 16px;text-align:center;'
            f'color:#2B1257;">{safe_otp}</div>'
            '<p style="font-size:13px;color:#6B568E;margin-top:20px;">'
            "إذا لم تقم بإنشاء هذا الحساب، يمكنك تجاهل هذه الرسالة.</p>"
            "</div>"
        )
        text_content = (
            f"أهلًا {username}،\n\n"
            "يرجى تأكيد بريدك الإلكتروني في CodeGuard AI عبر الرابط التالي:\n"
            f"{verify_url}\n\n"
            f"أو استخدم رمز التحقق: {otp} (صالح لمدة {expire_minutes} دقيقة).\n"
        )
    else:
        subject = "Verify your email address - CodeGuard AI"
        html_content = (
            '<div style="font-family:Segoe UI,Arial,sans-serif;max-width:560px;margin:0 auto;'
            'padding:24px;background:#F6F2FB;color:#1F0C3D;border-radius:12px;">'
            '<h2 style="color:#4A2088;margin-top:0;">Welcome to CodeGuard AI</h2>'
            f"<p>Hi <strong>{safe_user}</strong>,</p>"
            "<p>Please verify your email address to activate your account and access CodeGuard AI features.</p>"
            f'<p style="margin:24px 0;"><a href="{safe_url}" '
            'style="display:inline-block;background:#4A2088;color:#FFFFFF;text-decoration:none;'
            'padding:12px 22px;border-radius:8px;font-weight:700;">Verify Email Address</a></p>'
            f"<p>Or enter this one-time verification code (expires in {expire_minutes} minutes):</p>"
            f'<div style="font-size:24px;font-weight:800;letter-spacing:6px;background:#FFFFFF;'
            f'border:1px solid #E2D9EE;border-radius:8px;padding:12px 16px;text-align:center;'
            f'color:#2B1257;">{safe_otp}</div>'
            '<p style="font-size:13px;color:#6B568E;margin-top:20px;">'
            "If you did not create this account, you can safely ignore this email.</p>"
            "</div>"
        )
        text_content = (
            f"Hi {username},\n\n"
            "Please verify your email address for CodeGuard AI using this link:\n"
            f"{verify_url}\n\n"
            f"Or enter this one-time verification code: {otp} (expires in {expire_minutes} minutes).\n"
        )

    headers = {
        "accept": "application/json",
        "content-type": "application/json",
        "api-key": cfg["api_key"],
    }
    payload = {
        "sender": {
            "name": cfg["sender_name"],
            "email": cfg["sender_email"],
        },
        "to": [
            {
                "email": to_email,
                "name": username,
            }
        ],
        "subject": subject,
        "htmlContent": html_content,
        "textContent": text_content,
    }

    try:
        with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            resp = client.post(BREVO_EMAIL_URL, headers=headers, json=payload)
    except httpx.TimeoutException:
        raise EmailDeliveryError(
            504,
            "Timed out while sending verification email. Please try again.",
        )
    except httpx.HTTPError:
        raise EmailDeliveryError(
            502,
            "Could not reach the email verification service. Please try again later.",
        )

    if resp.status_code in (401, 403):
        raise EmailDeliveryError(
            502,
            "Email service authentication failed. Please check BREVO_API_KEY.",
        )
    if resp.status_code == 429:
        raise EmailDeliveryError(
            429,
            "Email service rate limit reached. Please wait a moment and try again.",
        )
    if resp.status_code not in (200, 201, 202):
        raise EmailDeliveryError(
            502,
            f"Failed to send verification email via Brevo (status {resp.status_code}).",
        )

    try:
        data = resp.json()
    except ValueError:
        data = {}

    return {"sent": True, "message_id": data.get("messageId")}
