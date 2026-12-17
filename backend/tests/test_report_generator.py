import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.report_generator import generate_report, report_to_text  # noqa: E402


def item(severity="Low"):
    return {"agent": "A", "issue": "x", "line": 1, "severity": severity,
            "description": "d", "suggestion": "s"}


def results(**kw):
    base = {"status": "success", "bugs": [], "security": [],
            "quality": {"score": 9.0, "issues": []}, "optimization": []}
    base.update(kw)
    return base


def test_counts_come_from_results():
    r = generate_report(results(bugs=[item(), item()], security=[item("High")],
                                optimization=[item()], quality={"score": 7.5, "issues": [item()]}))
    s = r["summary"]
    assert (s["bugs_count"], s["security_count"], s["optimization_count"], s["quality_count"]) == (2, 1, 1, 1)
    assert s["quality_score"] == 7.5 and s["total_count"] == 5


def test_clean_code_does_not_claim_safe():
    text = " ".join(generate_report(results())["recommendation"])
    assert "does not guarantee" in text


def test_high_security_warning():
    r = generate_report(results(security=[item("High")]))
    assert any("High severity" in n for n in r["recommendation"])


def test_failed_agent_is_handled():
    r = generate_report(results(security={"error": "boom"}))
    assert r["summary"]["security_count"] is None
    assert r["summary"]["failed_agents"] == ["security"]
    assert "Not available" in report_to_text(r)


def test_garbage_input_does_not_crash():
    assert generate_report(None)["summary"]["total_count"] == 0
    assert generate_report({"bugs": "x", "quality": 5})["summary"]["total_count"] == 0
