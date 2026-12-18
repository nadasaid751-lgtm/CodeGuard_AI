"""Automated tests for Brevo email verification, token security, and resend rate limits."""

from datetime import datetime, timedelta, timezone
import os
import sys
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient
from psycopg.errors import UniqueViolation

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import api.deps as api_deps  # noqa: E402
import api.main as api_main  # noqa: E402
from api.main import app  # noqa: E402
import api.routes_auth as routes_auth  # noqa: E402
from api.security import create_token  # noqa: E402
import utils.email_service as email_service  # noqa: E402


class _FakeResult:
    def __init__(self, rows=None, rowcount=0):
        self._rows = list(rows or [])
        self.rowcount = rowcount

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)


class _InMemoryAuthDB:
    """Minimal transactional in-memory store mimicking the Postgres queries in routes_auth and deps."""

    def __init__(self):
        self.users = []
        self.verifications = []
        self._next_user_id = 1
        self._next_ver_id = 1
        self._snapshot = None

    def begin(self):
        self._snapshot = (
            [dict(u) for u in self.users],
            [dict(v) for v in self.verifications],
            self._next_user_id,
            self._next_ver_id,
        )

    def rollback(self):
        if self._snapshot is not None:
            u, v, uid, vid = self._snapshot
            self.users, self.verifications = u, v
            self._next_user_id, self._next_ver_id = uid, vid

    def commit(self):
        self._snapshot = (
            [dict(u) for u in self.users],
            [dict(v) for v in self.verifications],
            self._next_user_id,
            self._next_ver_id,
        )

    def execute(self, sql, params=()):
        q = " ".join(sql.split())

        if q.startswith("INSERT INTO users"):
            username, email, pw_hash = params
            for u in self.users:
                if u["username"].lower() == username.lower() or u["email"].lower() == email.lower():
                    raise UniqueViolation("duplicate key")
            row = {
                "id": self._next_user_id,
                "username": username,
                "email": email,
                "password_hash": pw_hash,
                "email_verified": False,
                "email_verified_at": None,
                "created_at": datetime.now(timezone.utc),
            }
            self._next_user_id += 1
            self.users.append(row)
            return _FakeResult([{
                "id": row["id"],
                "username": row["username"],
                "email": row["email"],
                "email_verified": row["email_verified"],
            }], 1)

        if q.startswith("INSERT INTO email_verifications"):
            user_id, token_hash, otp_hash, expires_at = params
            row = {
                "id": self._next_ver_id,
                "user_id": user_id,
                "token_hash": token_hash,
                "otp_hash": otp_hash,
                "attempts": 0,
                "expires_at": expires_at,
                "used_at": None,
                "created_at": datetime.now(timezone.utc),
            }
            self._next_ver_id += 1
            self.verifications.append(row)
            return _FakeResult([], 1)

        if "SELECT * FROM users WHERE LOWER(username) = LOWER(%s) OR LOWER(email) = LOWER(%s)" in q:
            u_ident, e_ident = params
            for u in self.users:
                if u["username"].lower() == u_ident.lower() or u["email"].lower() == e_ident.lower():
                    return _FakeResult([dict(u)])
            return _FakeResult([])

        if "SELECT id, username, email, email_verified FROM users WHERE LOWER(email) = LOWER(%s) OR LOWER(username) = LOWER(%s)" in q:
            e_ident, u_ident = params
            for u in self.users:
                if u["email"].lower() == e_ident.lower() or u["username"].lower() == u_ident.lower():
                    return _FakeResult([{
                        "id": u["id"],
                        "username": u["username"],
                        "email": u["email"],
                        "email_verified": u["email_verified"],
                    }])
            return _FakeResult([])

        if "SELECT id, username, email, email_verified FROM users WHERE id = %s" in q:
            uid = params[0]
            for u in self.users:
                if u["id"] == uid:
                    return _FakeResult([{
                        "id": u["id"],
                        "username": u["username"],
                        "email": u["email"],
                        "email_verified": u["email_verified"],
                    }])
            return _FakeResult([])

        if "SELECT id, email_verified FROM users WHERE LOWER(email) = LOWER(%s)" in q:
            email = params[0]
            for u in self.users:
                if u["email"].lower() == email.lower():
                    return _FakeResult([{"id": u["id"], "email_verified": u["email_verified"]}])
            return _FakeResult([])

        if "FROM email_verifications ev JOIN users u ON u.id = ev.user_id WHERE ev.token_hash = %s" in q:
            token_hash = params[0]
            for v in self.verifications:
                if v["token_hash"] == token_hash:
                    user = next((u for u in self.users if u["id"] == v["user_id"]), None)
                    merged = dict(v)
                    merged["email_verified"] = user["email_verified"] if user else False
                    return _FakeResult([merged])
            return _FakeResult([])

        if "SELECT * FROM email_verifications WHERE user_id = %s ORDER BY id DESC LIMIT 1" in q:
            uid = params[0]
            matches = [v for v in self.verifications if v["user_id"] == uid]
            return _FakeResult([dict(matches[-1])] if matches else [])

        if "SELECT created_at FROM email_verifications WHERE user_id = %s ORDER BY id DESC LIMIT 1" in q:
            uid = params[0]
            matches = [v for v in self.verifications if v["user_id"] == uid]
            return _FakeResult([{"created_at": matches[-1]["created_at"]}] if matches else [])

        if "SELECT COUNT(*) AS cnt FROM email_verifications WHERE user_id = %s AND created_at >= %s" in q:
            uid, since = params
            cnt = sum(1 for v in self.verifications if v["user_id"] == uid and v["created_at"] >= since)
            return _FakeResult([{"cnt": cnt}])

        if q.startswith("UPDATE email_verifications SET used_at = %s WHERE user_id = %s AND used_at IS NULL"):
            now, uid = params
            count = 0
            for v in self.verifications:
                if v["user_id"] == uid and v["used_at"] is None:
                    v["used_at"] = now
                    count += 1
            return _FakeResult([], count)

        if q.startswith("UPDATE email_verifications SET used_at = %s WHERE id = %s"):
            now, vid = params
            for v in self.verifications:
                if v["id"] == vid:
                    v["used_at"] = now
                    return _FakeResult([], 1)
            return _FakeResult([], 0)

        if q.startswith("UPDATE email_verifications SET attempts = %s, used_at = %s WHERE id = %s"):
            attempts, now, vid = params
            for v in self.verifications:
                if v["id"] == vid:
                    v["attempts"] = attempts
                    v["used_at"] = now
                    return _FakeResult([], 1)
            return _FakeResult([], 0)

        if q.startswith("UPDATE email_verifications SET attempts = %s WHERE id = %s"):
            attempts, vid = params
            for v in self.verifications:
                if v["id"] == vid:
                    v["attempts"] = attempts
                    return _FakeResult([], 1)
            return _FakeResult([], 0)

        if q.startswith("UPDATE users SET email_verified = TRUE"):
            now, uid = params
            for u in self.users:
                if u["id"] == uid:
                    u["email_verified"] = True
                    u["email_verified_at"] = now
                    return _FakeResult([{
                        "id": u["id"],
                        "username": u["username"],
                        "email": u["email"],
                        "email_verified": True,
                    }], 1)
            return _FakeResult([], 0)

        raise AssertionError(f"Unhandled SQL in test fake: {q}")


class _FakeConnCtx:
    def __init__(self, db: _InMemoryAuthDB):
        self.db = db

    def __enter__(self):
        self.db.begin()
        return self.db

    def __exit__(self, exc_type, exc, tb):
        if exc_type is not None:
            self.db.rollback()
        else:
            self.db.commit()
        return False


class _FakeHttpResponse:
    def __init__(self, status_code=201, json_data=None):
        self.status_code = status_code
        self._json = json_data or {"messageId": "<msg-123@brevo>"}

    def json(self):
        return self._json


@pytest.fixture()
def verify_env(monkeypatch):
    db = _InMemoryAuthDB()
    sent_emails = []

    monkeypatch.setattr(api_main, "init_db", lambda: None)
    monkeypatch.setattr(routes_auth, "connect", lambda: _FakeConnCtx(db))
    monkeypatch.setattr(api_deps, "connect", lambda: _FakeConnCtx(db))

    monkeypatch.setenv("BREVO_API_KEY", "xkeysib-test-secret-do-not-leak")
    monkeypatch.setenv("BREVO_SENDER_EMAIL", "noreply@codeguard.local")
    monkeypatch.setenv("BREVO_SENDER_NAME", "CodeGuard AI")
    monkeypatch.setenv("EMAIL_RESEND_COOLDOWN_SECONDS", "0")
    monkeypatch.setenv("EMAIL_RESEND_MAX_PER_HOUR", "5")

    class _FakeBrevoClient:
        def __init__(self, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            sent_emails.append({"url": url, "headers": headers, "json": json})
            return _FakeHttpResponse(201, {"messageId": "<brevo-msg-1>"})

    monkeypatch.setattr(email_service.httpx, "Client", _FakeBrevoClient)

    app.dependency_overrides.clear()
    with TestClient(app) as client:
        yield client, db, sent_emails
    app.dependency_overrides.clear()


def _extract_token_from_sent(sent_item) -> str:
    html_body = sent_item["json"]["htmlContent"]
    # Grab verify_token=... from href="..."
    marker = "verify_token="
    start = html_body.index(marker) + len(marker)
    end = html_body.index('"', start)
    return parse_qs(urlparse("https://x.local/index.html?" + html_body[start - len(marker):end]).query)["verify_token"][0]


def test_register_sends_brevo_email_and_blocks_unverified_login_and_protected_routes(verify_env):
    client, db, sent_emails = verify_env

    reg = client.post(
        "/api/auth/register",
        json={"username": "nadia", "email": "nadia@example.com", "password": "password123"},
    )
    assert reg.status_code == 201
    body = reg.json()
    assert body["verification_required"] is True
    assert body["email_sent"] is True
    assert "token" not in body
    assert body["user"]["email_verified"] is False

    # Brevo API accepted the request, but account MUST still be unverified until link/OTP completed
    assert len(sent_emails) == 1
    assert sent_emails[0]["url"] == email_service.BREVO_EMAIL_URL
    assert sent_emails[0]["headers"]["api-key"] == "xkeysib-test-secret-do-not-leak"
    assert sent_emails[0]["json"]["sender"]["email"] == "noreply@codeguard.local"
    assert sent_emails[0]["json"]["to"][0]["email"] == "nadia@example.com"
    assert db.users[0]["email_verified"] is False

    # Unverified login must be rejected with 403
    login_unverified = client.post(
        "/api/auth/login",
        json={"identifier": "nadia@example.com", "password": "password123"},
    )
    assert login_unverified.status_code == 403
    assert login_unverified.json()["code"] == "EMAIL_NOT_VERIFIED"

    # Even with a valid JWT structure, protected routes must reject unverified users with 403
    unverified_token = create_token(db.users[0]["id"])
    headers = {"Authorization": f"Bearer {unverified_token}"}
    assert client.get("/api/auth/me", headers=headers).status_code == 403
    assert client.post("/api/analyze", json={"code": "x = 1"}, headers=headers).status_code == 403
    assert client.post("/api/chat", json={"message": "Explain Python"}, headers=headers).status_code == 403


def test_successful_token_verification_is_single_use_and_allows_login(verify_env):
    client, db, sent_emails = verify_env

    client.post(
        "/api/auth/register",
        json={"username": "omar", "email": "omar@example.com", "password": "password123"},
    )
    raw_token = _extract_token_from_sent(sent_emails[0])

    # Token is stored hashed, not raw
    assert db.verifications[0]["token_hash"] != raw_token

    vr = client.post("/api/auth/verify-email", json={"token": raw_token})
    assert vr.status_code == 200
    assert vr.json()["verified"] is True
    assert vr.json()["user"]["email_verified"] is True

    # Single-use: reusing the same token must fail
    reuse = client.post("/api/auth/verify-email", json={"token": raw_token})
    assert reuse.status_code == 400
    assert "already been used" in reuse.json()["detail"].lower()

    # Now login succeeds and protected endpoints work
    lr = client.post(
        "/api/auth/login",
        json={"identifier": "omar", "password": "password123"},
    )
    assert lr.status_code == 200
    token = lr.json()["token"]
    assert lr.json()["user"]["email_verified"] is True

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email_verified"] is True


def test_successful_otp_verification_and_wrong_otp_attempts(verify_env):
    client, _, sent_emails = verify_env

    client.post(
        "/api/auth/register",
        json={"username": "lina", "email": "lina@example.com", "password": "password123"},
    )
    # Extract 6-digit OTP from textContent
    text_body = sent_emails[0]["json"]["textContent"]
    otp = [w for w in text_body.split() if w.isdigit() and len(w) == 6][0]

    bad = client.post("/api/auth/verify-email", json={"email": "lina@example.com", "otp": "000000" if otp != "000000" else "111111"})
    assert bad.status_code == 400

    ok = client.post("/api/auth/verify-email", json={"email": "lina@example.com", "otp": otp})
    assert ok.status_code == 200
    assert ok.json()["verified"] is True


def test_otp_lockout_after_max_invalid_attempts(verify_env):
    client, _, sent_emails = verify_env

    client.post(
        "/api/auth/register",
        json={"username": "karim", "email": "karim@example.com", "password": "password123"},
    )
    text_body = sent_emails[0]["json"]["textContent"]
    otp = [w for w in text_body.split() if w.isdigit() and len(w) == 6][0]
    wrong_otp = "000000" if otp != "000000" else "111111"

    for _ in range(email_service.MAX_OTP_ATTEMPTS):
        r = client.post("/api/auth/verify-email", json={"email": "karim@example.com", "otp": wrong_otp})
        assert r.status_code == 400

    # Even the valid OTP is now invalidated after exceeding max attempts
    locked = client.post("/api/auth/verify-email", json={"email": "karim@example.com", "otp": otp})
    assert locked.status_code == 400
    assert "already been used" in locked.json()["detail"].lower()


def test_invalid_missing_and_expired_tokens(verify_env):
    client, db, sent_emails = verify_env

    # Missing token and OTP
    assert client.post("/api/auth/verify-email", json={}).status_code == 400

    # Invalid token
    bad = client.post("/api/auth/verify-email", json={"token": "nonexistent-token-123"})
    assert bad.status_code == 400
    assert "invalid" in bad.json()["detail"].lower()

    # Expired token
    client.post(
        "/api/auth/register",
        json={"username": "tariq", "email": "tariq@example.com", "password": "password123"},
    )
    raw_token = _extract_token_from_sent(sent_emails[0])
    db.verifications[0]["expires_at"] = datetime.now(timezone.utc) - timedelta(minutes=5)

    exp = client.post("/api/auth/verify-email", json={"token": raw_token})
    assert exp.status_code == 400
    assert "expired" in exp.json()["detail"].lower()
    assert db.users[0]["email_verified"] is False


def test_resend_verification_invalidates_old_token_and_enforces_rate_limits(verify_env, monkeypatch):
    client, db, sent_emails = verify_env

    client.post(
        "/api/auth/register",
        json={"username": "salma", "email": "salma@example.com", "password": "password123"},
    )
    first_token = _extract_token_from_sent(sent_emails[0])

    # Cooldown check when enabled
    monkeypatch.setenv("EMAIL_RESEND_COOLDOWN_SECONDS", "60")
    too_soon = client.post(
        "/api/auth/resend-verification",
        json={"identifier": "salma@example.com"},
    )
    assert too_soon.status_code == 429

    # Disable cooldown, test hourly cap & old-token invalidation
    monkeypatch.setenv("EMAIL_RESEND_COOLDOWN_SECONDS", "0")
    monkeypatch.setenv("EMAIL_RESEND_MAX_PER_HOUR", "2")

    ok_resend = client.post(
        "/api/auth/resend-verification",
        json={"identifier": "salma@example.com"},
    )
    assert ok_resend.status_code == 200
    assert len(sent_emails) == 2
    second_token = _extract_token_from_sent(sent_emails[1])
    assert second_token != first_token

    # Hourly limit reached (2 records created within the last hour: initial + 1 resend)
    over_hourly = client.post(
        "/api/auth/resend-verification",
        json={"identifier": "salma@example.com"},
    )
    assert over_hourly.status_code == 429

    # Old token must no longer work
    old_res = client.post("/api/auth/verify-email", json={"token": first_token})
    assert old_res.status_code == 400

    # New token verifies successfully
    new_res = client.post("/api/auth/verify-email", json={"token": second_token})
    assert new_res.status_code == 200

    # Already-verified user cannot resend
    already = client.post(
        "/api/auth/resend-verification",
        json={"identifier": "salma@example.com"},
    )
    assert already.status_code == 400
    assert "already verified" in already.json()["detail"].lower()


def test_brevo_failure_or_missing_config_does_not_create_verified_user(verify_env, monkeypatch):
    client, db, _ = verify_env

    # Missing Brevo credentials -> 503 and rollback
    monkeypatch.delenv("BREVO_API_KEY", raising=False)
    monkeypatch.setattr(email_service, "_read_dotenv_var", lambda _: "")
    r_missing = client.post(
        "/api/auth/register",
        json={"username": "noemailcfg", "email": "cfg@example.com", "password": "password123"},
    )
    assert r_missing.status_code == 503
    assert db.users == []

    # Brevo auth error -> 502, secret not leaked, user rolled back
    secret = "xkeysib-never-leak-this"
    monkeypatch.setenv("BREVO_API_KEY", secret)
    monkeypatch.setenv("BREVO_SENDER_EMAIL", "noreply@codeguard.local")

    class _FailBrevoClient:
        def __init__(self, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            return _FakeHttpResponse(401, {"message": "unauthorized"})

    monkeypatch.setattr(email_service.httpx, "Client", _FailBrevoClient)
    r_fail = client.post(
        "/api/auth/register",
        json={"username": "failbrevo", "email": "fail@example.com", "password": "password123"},
    )
    assert r_fail.status_code == 502
    assert secret not in r_fail.text
    assert db.users == []
