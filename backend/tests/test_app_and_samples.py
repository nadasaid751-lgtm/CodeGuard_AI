"""End-to-end checks: sample files through the analysis pipeline."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pytest  # noqa: E402

from core.orchestrator import run_analysis  # noqa: E402


def sample(name):
    with open(os.path.join(ROOT, "sample_codes", name), encoding="utf-8") as f:
        return f.read()


def test_clean_code():
    r = run_analysis(sample("clean_code.py"))
    assert r["status"] == "success"
    assert r["bugs"] == [] and r["security"] == []


def test_buggy_code_detects_unused_variable():
    r = run_analysis(sample("buggy_code.py"))
    assert any("unused" in i["description"].lower() for i in r["bugs"])


def test_insecure_code_detects_shell_true():
    r = run_analysis(sample("insecure_code.py"))
    assert any("shell" in i["description"].lower() for i in r["security"])


def test_syntax_error_code():
    r = run_analysis(sample("syntax_error_code.py"))
    assert r["bugs"][0]["issue"] == "Syntax Error"


def test_empty_code():
    assert run_analysis("")["status"] == "empty"
