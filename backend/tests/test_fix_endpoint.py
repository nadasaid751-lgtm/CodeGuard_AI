"""Tests for the AI-powered /api/fix endpoint, Markdown fence extraction, and failure handling."""

import ast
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


def test_fix_requires_authentication(monkeypatch):
    monkeypatch.setattr(api_main, "init_db", lambda: None)
    app.dependency_overrides.clear()
    with TestClient(app) as client:
        assert client.post("/api/fix", json={"code": "x = 1\n"}).status_code == 401


def test_fix_rejects_empty_code(authed_client):
    assert authed_client.post("/api/fix", json={"code": "   \n"}).status_code == 400


def test_fix_sends_code_and_issues_and_fixes_buggy_code(authed_client, monkeypatch):
    captured = {}
    buggy_code = (
        "import subprocess\n\n"
        "def run_command(user_input):\n"
        "    unused = 50\n"
        '    subprocess.call("echo " + user_input, shell=True)\n'
        "    return missing_var\n"
    )
    fixed_reply = (
        "Here is the fixed code:\n\n"
        "```python\n"
        "import subprocess\n\n"
        "def run_command(user_input):\n"
        '    """Safely echo user input."""\n'
        '    subprocess.call(["echo", user_input])\n'
        "    return user_input\n"
        "```\n"
    )

    class _FakeClient:
        def __init__(self, timeout=None):
            captured["timeout"] = timeout

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            captured["url"] = url
            captured["json"] = json
            return _FakeResponse(
                200,
                {
                    "model": "openai/gpt-oss-120b",
                    "choices": [{"message": {"role": "assistant", "content": fixed_reply}}],
                },
            )

    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_key")
    monkeypatch.setattr(grok_client.httpx, "Client", _FakeClient)

    issues = [
        {
            "section": "bugs",
            "line": 4,
            "severity": "Medium",
            "issue": "W0612",
            "description": "Unused variable 'unused'",
            "suggestion": "Remove the unused variable.",
        },
        {
            "section": "bugs",
            "line": 6,
            "severity": "High",
            "issue": "E0602",
            "description": "Undefined variable 'missing_var'",
            "suggestion": "Define or return a valid variable.",
        },
        {
            "section": "security",
            "line": 5,
            "severity": "High",
            "issue": "subprocess_popen_with_shell_equals_true",
            "description": "subprocess call with shell=True identified",
            "suggestion": "Pass a list of arguments without shell=True.",
        },
    ]

    res = authed_client.post(
        "/api/fix",
        json={"code": buggy_code, "issues": issues, "language": "en"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["changed"] is True
    assert body["fixed_code"] != buggy_code
    assert "shell=True" not in body["fixed_code"]
    assert "unused" not in body["fixed_code"]
    assert "missing_var" not in body["fixed_code"]
    assert 'subprocess.call(["echo", user_input])' in body["fixed_code"]
    assert "```" not in body["fixed_code"]
    ast.parse(body["fixed_code"])

    prompt_sent = captured["json"]["messages"][1]["content"]
    assert "Unused variable 'unused'" in prompt_sent
    assert "Undefined variable 'missing_var'" in prompt_sent
    assert "subprocess call with shell=True" in prompt_sent
    assert buggy_code.strip() in prompt_sent


def test_fix_auto_analyzes_when_issues_omitted(authed_client, monkeypatch):
    captured = {}
    buggy_code = "def calc():\n    unused = 50\n    return 10 / 0\n"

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
                                "content": "```python\ndef calc():\n    return 10 / 1\n```",
                            }
                        }
                    ],
                },
            )

    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_key")
    monkeypatch.setattr(grok_client.httpx, "Client", _FakeClient)

    res = authed_client.post("/api/fix", json={"code": buggy_code})
    assert res.status_code == 200
    body = res.json()
    assert body["changed"] is True
    assert body["fixed_code"] == "def calc():\n    return 10 / 1\n"
    assert "unused" in captured["json"]["messages"][1]["content"].lower()


def test_extract_code_from_markdown_variants():
    assert (
        grok_client._extract_code_from_markdown("```PY\nx = 1\n    \n```")
        == "x = 1\n"
    )
    assert (
        grok_client._extract_code_from_markdown("~~~python\ndef f():\n    return 2\n~~~")
        == "def f():\n    return 2\n"
    )
    # Unclosed fence
    assert (
        grok_client._extract_code_from_markdown("```python\ndef f():\n    return 3\n")
        == "def f():\n    return 3\n"
    )
    # Explanation-only prose (not valid Python) must be rejected
    assert (
        grok_client._extract_code_from_markdown("You should remove unused variables and avoid shell=True.")
        == ""
    )


def test_fix_rejects_prose_same_code_and_invalid_syntax(authed_client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_key")
    buggy = "def f():\n    unused = 1\n    return 2\n"
    issues = [{"section": "bugs", "line": 2, "severity": "Medium", "issue": "W0612", "description": "Unused variable"}]

    for bad_reply in (
        "Just remove the unused variable.",
        f"```python\n{buggy}```",
        "```python\ndef broken(:\n    pass\n```",
    ):
        class _BadReplyClient:
            def __init__(self, timeout=None):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def post(self, url, headers=None, json=None):
                return _FakeResponse(
                    200,
                    {"model": "openai/gpt-oss-120b", "choices": [{"message": {"content": bad_reply}}]},
                )

        monkeypatch.setattr(grok_client.httpx, "Client", _BadReplyClient)
        res = authed_client.post("/api/fix", json={"code": buggy, "issues": issues})
        assert res.status_code == 502
        assert "fixed_code" not in res.json()


def test_fix_api_failures_and_empty_responses(authed_client, monkeypatch):
    payload = {
        "code": "x = eval(y)\n",
        "issues": [{"section": "security", "line": 1, "severity": "Medium", "issue": "blacklist", "description": "eval"}],
    }

    # Missing API key -> 503
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(grok_client, "_read_key_from_dotenv", lambda: "")
    assert authed_client.post("/api/fix", json=payload).status_code == 503

    secret = "gsk_secret_should_not_leak"
    monkeypatch.setenv("GROQ_API_KEY", secret)

    # Empty choices -> 502
    class _EmptyChoicesClient:
        def __init__(self, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            return _FakeResponse(200, {"model": "openai/gpt-oss-120b", "choices": []})

    monkeypatch.setattr(grok_client.httpx, "Client", _EmptyChoicesClient)
    assert authed_client.post("/api/fix", json=payload).status_code == 502

    # Empty content -> 502
    class _EmptyContentClient:
        def __init__(self, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            return _FakeResponse(200, {"model": "openai/gpt-oss-120b", "choices": [{"message": {"content": "   "}}]})

    monkeypatch.setattr(grok_client.httpx, "Client", _EmptyContentClient)
    assert authed_client.post("/api/fix", json=payload).status_code == 502

    # Auth failure -> 502 without leaking secret
    class _AuthFailClient:
        def __init__(self, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            return _FakeResponse(401, {"error": {"message": "Invalid API Key"}})

    monkeypatch.setattr(grok_client.httpx, "Client", _AuthFailClient)
    auth_res = authed_client.post("/api/fix", json=payload)
    assert auth_res.status_code == 502
    assert secret not in auth_res.text

    # Rate limit -> 429
    class _RateLimitClient:
        def __init__(self, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            return _FakeResponse(429, {"error": "rate limit"})

    monkeypatch.setattr(grok_client.httpx, "Client", _RateLimitClient)
    assert authed_client.post("/api/fix", json=payload).status_code == 429

    # Timeout -> 504
    class _TimeoutClient:
        def __init__(self, timeout=None):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def post(self, url, headers=None, json=None):
            raise httpx.ReadTimeout("timeout")

    monkeypatch.setattr(grok_client.httpx, "Client", _TimeoutClient)
    assert authed_client.post("/api/fix", json=payload).status_code == 504


def test_fix_clean_code_returns_empty_fixed_code_not_original(authed_client):
    clean = '"""Clean module."""\n\n\ndef add(a, b):\n    """Return sum."""\n    return a + b\n'
    res = authed_client.post("/api/fix", json={"code": clean, "issues": []})
    assert res.status_code == 200
    body = res.json()
    assert body["changed"] is False
    assert body["fixed_code"] == ""
