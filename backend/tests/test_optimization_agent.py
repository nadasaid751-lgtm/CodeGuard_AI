import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.optimization_agent import analyze_optimization  # noqa: E402

REQUIRED_KEYS = {"agent", "issue", "line", "severity", "description", "suggestion"}


def issues_named(results, name):
    return [r for r in results if r["issue"] == name]


# ---- the 3 cases required by the task ------------------------------------

def test_loop_append_suggests_comprehension():
    code = "numbers = []\n\nfor i in range(10):\n    numbers.append(i * 2)\n"
    results = analyze_optimization(code)
    found = issues_named(results, "Unnecessary loop for list creation")
    assert len(found) == 1
    assert found[0]["line"] == 1
    assert found[0]["optimized_code"] == "numbers = [i * 2 for i in range(10)]"
    assert REQUIRED_KEYS <= set(found[0])
    assert found[0]["agent"] == "Optimization Agent"


def test_clean_code_has_no_suggestions():
    code = "def calculate_sum(a, b):\n    return a + b\n"
    assert analyze_optimization(code) == []


def test_repeated_operation_detected():
    code = 'message = "hello world"\n\nprint(message.upper())\nprint(message.upper())\n'
    results = analyze_optimization(code)
    found = issues_named(results, "Repeated operation")
    assert len(found) == 1
    assert found[0]["line"] == 3
    assert "message.upper()" in found[0]["description"]


# ---- other rules ---------------------------------------------------------

def test_constant_expression():
    results = analyze_optimization("result = 10 * 2\n")
    found = issues_named(results, "Constant expression")
    assert len(found) == 1
    assert found[0]["optimized_code"] == "20"


def test_nested_constant_reported_once():
    results = analyze_optimization("x = 10 * 2 + 3\n")
    found = issues_named(results, "Constant expression")
    assert len(found) == 1
    assert found[0]["optimized_code"] == "23"


def test_division_by_zero_constant_is_ignored_not_crashing():
    assert analyze_optimization("x = 1 / 0\n") == []


def test_string_concat_not_flagged():
    assert analyze_optimization('x = "a" + "b"\n') == []


def test_loop_with_condition():
    code = "evens = []\nfor n in range(10):\n    if n % 2 == 0:\n        evens.append(n)\n"
    found = issues_named(analyze_optimization(code), "Unnecessary loop for list creation")
    assert found[0]["optimized_code"] == "evens = [n for n in range(10) if n % 2 == 0]"


# ---- safety: must NOT suggest changes that alter behaviour ---------------

def test_no_suggestion_when_list_read_inside_loop():
    code = "r = []\nfor i in range(3):\n    r.append(len(r))\n"
    assert not issues_named(analyze_optimization(code), "Unnecessary loop for list creation")


def test_no_suggestion_when_loop_var_used_after():
    code = "r = []\nfor i in range(3):\n    r.append(i)\nprint(i)\n"
    assert not issues_named(analyze_optimization(code), "Unnecessary loop for list creation")


def test_impure_repeated_calls_not_flagged():
    code = "items = [1]\nitems.pop()\nitems.pop()\n"
    assert analyze_optimization(code) == []


def test_repeated_call_not_flagged_if_variable_reassigned():
    code = 's = "a"\nprint(s.upper())\ns = "b"\nprint(s.upper())\n'
    assert not issues_named(analyze_optimization(code), "Repeated operation")


# ---- error handling ------------------------------------------------------

def test_syntax_error():
    results = analyze_optimization("def f(:\n    pass\n")
    assert len(results) == 1
    assert results[0]["issue"] == "Syntax Error"
    assert results[0]["line"] == 1
    assert results[0]["severity"] == "High"


def test_empty_and_whitespace_and_none():
    assert analyze_optimization("") == []
    assert analyze_optimization("   \n\n") == []
    assert analyze_optimization(None) == []


def test_user_code_is_never_executed():
    code = 'import os\nos.system("echo SHOULD_NOT_RUN > /tmp/pwned_by_test")\nx = 2 * 3\n'
    analyze_optimization(code)
    assert not os.path.exists("/tmp/pwned_by_test")
