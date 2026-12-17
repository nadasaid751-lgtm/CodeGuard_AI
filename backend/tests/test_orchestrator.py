"""Tests use fake agents, so they test only the Orchestrator."""

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import orchestrator  # noqa: E402


def item(issue="Some Issue"):
    return {
        "agent": "Fake", "issue": issue, "line": 1, "severity": "Low",
        "description": "d", "suggestion": "s",
    }


@pytest.fixture(autouse=True)
def fake_agents(monkeypatch):
    agents = {
        "bugs": lambda code: [item(), item()],
        "security": lambda code: [item()],
        "quality": lambda code: {"score": 80, "issues": [item(), item(), item()]},
        "optimization": lambda code: [],
    }
    monkeypatch.setattr(orchestrator, "_AGENTS", agents)
    monkeypatch.setattr(orchestrator, "_IMPORT_ERRORS", {})
    return agents


def crash(code):
    raise RuntimeError("boom")


def test_all_agents_succeed():
    result = orchestrator.run_analysis("x = 1")
    assert result["status"] == "success"
    assert result["quality"]["score"] == 80
    summary = result["summary"]
    assert summary["bugs_count"] == 2
    assert summary["security_count"] == 1
    assert summary["quality_count"] == 3  # from "issues", not len(dict)
    assert summary["optimization_count"] == 0
    assert summary["total_count"] == 6


@pytest.mark.parametrize("broken", ["bugs", "security", "quality", "optimization"])
def test_one_failing_agent_does_not_stop_the_others(fake_agents, broken):
    fake_agents[broken] = crash
    result = orchestrator.run_analysis("x = 1")
    assert result["status"] == "partial"
    assert "boom" in result[broken]["error"]
    assert result["summary"]["failed_agents"] == [broken]
    assert result["summary"][f"{broken}_count"] is None
    for other in {"bugs", "security", "quality", "optimization"} - {broken}:
        assert "error" not in result[other]


def test_all_agents_fail(fake_agents):
    for name in fake_agents:
        fake_agents[name] = crash
    result = orchestrator.run_analysis("x = 1")
    assert result["status"] == "failed"
    assert result["summary"]["total_count"] == 0


@pytest.mark.parametrize("code", ["", "   \n", None])
def test_empty_code(fake_agents, code):
    for name in fake_agents:
        fake_agents[name] = crash  # must not be called
    result = orchestrator.run_analysis(code)
    assert result["status"] == "empty"
    assert result["message"]
    assert result["summary"]["failed_agents"] == []


@pytest.mark.parametrize("name, bad", [
    ("bugs", None),
    ("security", [{"issue": "missing keys"}]),
    ("quality", []),
    ("quality", {"score": 10}),
    ("optimization", ["text"]),
    ("quality", {"score": 5, "issues": [{"issue": "missing keys"}]}),
])
def test_wrong_result_format(fake_agents, name, bad):
    fake_agents[name] = lambda code: bad
    result = orchestrator.run_analysis("x = 1")
    assert "error" in result[name]
    assert result["summary"]["failed_agents"] == [name]


def test_internal_agent_error_is_not_counted_as_a_finding(fake_agents):
    fake_agents["bugs"] = lambda code: [item("Pylint Error")]
    result = orchestrator.run_analysis("x = 1")
    assert result["summary"]["bugs_count"] is None
    assert result["summary"]["failed_agents"] == ["bugs"]
    assert result["summary"]["warnings"]


def test_missing_agent_file_is_reported(monkeypatch):
    specs = dict(orchestrator._AGENT_SPECS)
    specs["security"] = ("agents.does_not_exist", "analyze_security")
    monkeypatch.setattr(orchestrator, "_AGENT_SPECS", specs)
    agents, errors = orchestrator._load_agents()
    assert "security" not in agents
    assert "agents.does_not_exist" in errors["security"]
    assert "optimization" in agents


def test_quality_notes_do_not_need_agent_key(fake_agents):
    note = item()
    del note["agent"]
    fake_agents["quality"] = lambda code: {"agent": "Code Quality Agent", "score": 7.5, "issues": [note]}
    result = orchestrator.run_analysis("x = 1")
    assert result["status"] == "success"
    assert result["summary"]["quality_count"] == 1


@pytest.mark.parametrize("name", [
    "Scanner Error", "Scanner Not Found", "Invalid Scanner Output", "Unexpected Error",
])
def test_security_scanner_problems_are_not_findings(fake_agents, name):
    fake_agents["security"] = lambda code: [item(name)]
    result = orchestrator.run_analysis("x = 1")
    assert result["summary"]["security_count"] is None
    assert result["summary"]["failed_agents"] == ["security"]


def test_quality_own_error_message_is_passed_through(fake_agents):
    fake_agents["quality"] = lambda code: {"agent": "Code Quality Agent", "error": "Syntax Error on line 1: bad"}
    result = orchestrator.run_analysis("x = 1")
    assert result["quality"] == {"error": "Syntax Error on line 1: bad"}
    assert result["summary"]["failed_agents"] == ["quality"]
    assert result["summary"]["quality_count"] is None
