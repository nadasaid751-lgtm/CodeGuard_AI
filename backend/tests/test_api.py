"""API tests: register, login, analyze, history (each user sees only their own)."""

import os
import sys

from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from api.main import app  # noqa: E402
from api.db import connect
import utils.email_service as email_service  # noqa: E402


CODE = "import subprocess\nsubprocess.call('ls', shell=True)\n"


@pytest.fixture()
def client(monkeypatch):
    test_url = os.environ.get("TEST_DATABASE_URL")
    if not test_url:
        pytest.skip("TEST_DATABASE_URL is not set")

    monkeypatch.setenv("DATABASE_URL", test_url)
    sent_tokens = {}

    def _fake_send(*, to_email, username, verify_url, otp, language="en"):
        qs = parse_qs(urlparse(verify_url).query)
        sent_tokens[to_email.lower()] = {"token": qs["verify_token"][0], "otp": otp}
        return {"sent": True, "message_id": "test-msg-id"}

    monkeypatch.setattr(email_service, "send_verification_email", _fake_send)
    import api.routes_auth as routes_auth
    monkeypatch.setattr(routes_auth, "send_verification_email", _fake_send)

    with TestClient(app) as c:
        c._sent_tokens = sent_tokens
        with connect() as conn:
            conn.execute("TRUNCATE TABLE email_verifications, analyses, users RESTART IDENTITY CASCADE")
        yield c


def signup(client, name="sara", email="sara@example.com", pw="password123"):
    r = client.post("/api/auth/register", json={"username": name, "email": email, "password": pw})
    assert r.status_code == 201, r.text
    assert r.json()["verification_required"] is True
    token = client._sent_tokens[email.lower()]["token"]
    vr = client.post("/api/auth/verify-email", json={"token": token})
    assert vr.status_code == 200, vr.text
    lr = client.post("/api/auth/login", json={"identifier": email, "password": pw})
    assert lr.status_code == 200, lr.text
    return {"Authorization": "Bearer " + lr.json()["token"]}


def test_register_login_and_me(client):
    h = signup(client)
    assert client.get("/api/auth/me", headers=h).json()["username"] == "sara"
    for ident in ("sara", "SARA@example.com"):
        r = client.post("/api/auth/login", json={"identifier": ident, "password": "password123"})
        assert r.status_code == 200 and r.json()["token"]


def test_duplicate_and_bad_input(client):
    signup(client)
    dup = client.post("/api/auth/register",
                      json={"username": "Sara", "email": "x@y.com", "password": "password123"})
    assert dup.status_code == 409
    short = client.post("/api/auth/register",
                        json={"username": "bob", "email": "b@y.com", "password": "123"})
    assert short.status_code == 422
    bad = client.post("/api/auth/login", json={"identifier": "sara", "password": "nope"})
    assert bad.status_code == 401


def test_protected_routes_need_token(client):
    assert client.get("/api/history").status_code == 401
    assert client.post("/api/analyze", json={"code": CODE}).status_code == 401
    bad = {"Authorization": "Bearer garbage"}
    assert client.get("/api/auth/me", headers=bad).status_code == 401


def test_analyze_saves_history_and_delete(client):
    h = signup(client)
    r = client.post("/api/analyze", json={"code": CODE, "filename": "x.py"}, headers=h)
    assert r.status_code == 201
    body = r.json()
    assert body["report"]["summary"]["security_count"] >= 1
    assert "CodeGuard AI Report" in body["report_text"]

    hist = client.get("/api/history", headers=h).json()
    assert hist["total"] == 1 and hist["items"][0]["filename"] == "x.py"
    one = client.get(f"/api/history/{body['id']}", headers=h).json()
    assert one["code"] == CODE

    assert client.delete(f"/api/history/{body['id']}", headers=h).status_code == 204
    assert client.get("/api/history", headers=h).json()["total"] == 0


def test_empty_code_rejected(client):
    h = signup(client)
    assert client.post("/api/analyze", json={"code": "  \n"}, headers=h).status_code == 400


def test_history_is_private(client):
    a = signup(client)
    b = signup(client, "omar", "omar@example.com")
    rid = client.post("/api/analyze", json={"code": CODE}, headers=a).json()["id"]
    assert client.get("/api/history", headers=b).json()["total"] == 0
    assert client.get(f"/api/history/{rid}", headers=b).status_code == 404
    assert client.delete(f"/api/history/{rid}", headers=b).status_code == 404
    assert client.get(f"/api/history/{rid}", headers=a).status_code == 200
