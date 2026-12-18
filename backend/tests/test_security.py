import pytest

from agents.security_agent import analyze_security


def test_normal_code_has_no_security_issues():
    code = """
x = 10
y = 20
print(x + y)
"""
    assert analyze_security(code) == []


def test_detects_eval():
    code = 'result = eval("2 + 2")'

    results = analyze_security(code)

    assert any(
        issue["issue"] == "blacklist"
        for issue in results
    )


def test_detects_subprocess_shell_true():
    code = """
import subprocess
subprocess.Popen("dir", shell=True)
"""
    results = analyze_security(code)

    assert any(
        issue["line"] == 3
        for issue in results
    )


def test_empty_code_returns_empty_list():
    assert analyze_security("") == []
    assert analyze_security("   ") == []
    assert analyze_security(None) == []


def test_syntax_error_is_reported():
    code = """
if x > 5
    print(x)
"""
    results = analyze_security(code)

    assert len(results) == 1
    assert results[0]["issue"] == "Syntax Error"
    assert results[0]["severity"] == "Info"


def test_user_code_is_never_executed(tmp_path):
    marker = tmp_path / "should_not_exist.txt"

    code = (
        f"open({str(marker)!r}, 'w').write('executed')"
    )

    analyze_security(code)

    assert not marker.exists()