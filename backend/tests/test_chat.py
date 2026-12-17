"""Tests for the Groq AI Assistant endpoint (/api/chat) and grok_client."""

import os
import sys

import httpx
import pytest
from fastapi.testclient import TestClient

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from api.deps import current_user  # noqa: E402
import api.main as api_main  # noqa: E402
from api.main import app  # noqa: E402
import utils.grok_client as grok_client  # noqa: E402


class _FakeResponse:
    def __init__(self, status_code=200, json_data=None, text=""):
        self.status_code = status_code
        self._json = json_data
        self.text = text

    def json(self):
        if isinstance(self._json, Exception):
            raise self._json
        return self._json


@pytest.fixture()
def authed_client(monkeypatch):
    monkeypatch.setattr(api_main, "init_db", lambda: None)
    app.dependency_overrides[current_user] = lambda: {
        "id": 1,
        "username": "testuser",
        "email": "test@example.com",
    }
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def test_chat_requires_authentication(monkeypatch):
    monkeypatch.setattr(api_main, "init_db", lambda: None)
    app.dependency_overrides.clear()
    with TestClient(app) as client:
        r1 = client.post("/api/chat", json={"message": "hello"})
        assert r1.status_code == 401
        r2 = client.post(
            "/api/chat",
            json={"message": "hello"},
            headers={"Authorization": "Bearer invalid-token"},
        )
        assert r2.status_code == 401


def test_chat_input_validation(authed_client):
    assert authed_client.post("/api/chat", json={"message": "   "}).status_code == 422
    assert authed_client.post("/api/chat", json={"message": "x" * 12001}).status_code == 422
    assert authed_client.post(
        "/api/chat",
        json={"message": "hi", "history": [{"role": "system", "content": "hack"}]},
    ).status_code == 422
    too_many = [{"role": "user", "content": "hi"}] * 31
    assert authed_client.post(
        "/api/chat",
        json={"message": "hi", "history": too_many},
    ).status_code == 422


def test_chat_success_and_history_forwarding(authed_client, monkeypatch):
    captured = {}

    class _FakeClient:
        def __init__(self, timeout=None):
            captured["timeout"] = timeout

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            captured["url"] = url
            captured["headers"] = headers
            captured["json"] = json
            return _FakeResponse(
                200,
                {
                    "model": "openai/gpt-oss-120b",
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": "Use a list instead of shell=True.",
                            }
                        }
                    ],
                },
            )

    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_secret_key")
    monkeypatch.setattr(grok_client.httpx, "Client", _FakeClient)

    res = authed_client.post(
        "/api/chat",
        json={
            "message": "How do I fix subprocess?",
            "history": [
                {"role": "user", "content": "Hi"},
                {"role": "assistant", "content": "Hello!"},
            ],
            "language": "en",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["reply"] == "Use a list instead of shell=True."
    assert body["model"] == "openai/gpt-oss-120b"
    assert captured["url"] == grok_client.GROQ_CHAT_URL
    assert captured["headers"]["Authorization"] == "Bearer gsk_test_secret_key"
    assert [m["role"] for m in captured["json"]["messages"]] == [
        "system",
        "user",
        "assistant",
        "user",
    ]
    sys_msg = captured["json"]["messages"][0]["content"]
    assert "standard fenced Markdown code blocks" in sys_msg
    assert "NEVER generate HTML <button> elements, <script> tags, or JavaScript copy handlers" in sys_msg


def test_chat_python_copy_button_prompt_uses_clean_code_block_rules(authed_client, monkeypatch):
    captured = {}

    class _FakeClient:
        def __init__(self, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            captured["json"] = json
            return _FakeResponse(
                200,
                {
                    "model": "openai/gpt-oss-120b",
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": "```python\ndef reverse_text(text):\n    return text[::-1]\n```",
                            }
                        }
                    ],
                },
            )

    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_secret_key")
    monkeypatch.setattr(grok_client.httpx, "Client", _FakeClient)

    res = authed_client.post(
        "/api/chat",
        json={"message": "Write a Python function to reverse text and include a Copy Code button."},
    )
    assert res.status_code == 200
    reply = res.json()["reply"]
    assert "```python" in reply
    assert "<button" not in reply.lower()
    assert "<script" not in reply.lower()
    assert "Copy Code" in captured["json"]["messages"][0]["content"]


def test_chat_missing_api_key(authed_client, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(grok_client, "_read_key_from_dotenv", lambda: "")
    res = authed_client.post("/api/chat", json={"message": "hello"})
    assert res.status_code == 503
    assert "GROQ_API_KEY" in res.json()["detail"]


def test_chat_invalid_api_key_does_not_leak_secret(authed_client, monkeypatch):
    secret = "gsk_super_secret_do_not_leak"

    class _FakeClient:
        def __init__(self, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            return _FakeResponse(
                401,
                {"error": {"message": "Invalid API Key"}},
            )

    monkeypatch.setenv("GROQ_API_KEY", secret)
    monkeypatch.setattr(grok_client.httpx, "Client", _FakeClient)

    res = authed_client.post("/api/chat", json={"message": "hello"})
    assert res.status_code == 502
    assert secret not in res.text


def test_chat_rate_limit_timeout_and_upstream_errors(authed_client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_key")

    class _RateLimitClient:
        def __init__(self, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            return _FakeResponse(429, {"error": "Too many requests"})

    monkeypatch.setattr(grok_client.httpx, "Client", _RateLimitClient)
    assert authed_client.post("/api/chat", json={"message": "hello"}).status_code == 429

    class _TimeoutClient:
        def __init__(self, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(grok_client.httpx, "Client", _TimeoutClient)
    assert authed_client.post("/api/chat", json={"message": "hello"}).status_code == 504

    class _ServerErrorClient:
        def __init__(self, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            return _FakeResponse(503, {"error": "unavailable"})

    monkeypatch.setattr(grok_client.httpx, "Client", _ServerErrorClient)
    assert authed_client.post("/api/chat", json={"message": "hello"}).status_code == 502
