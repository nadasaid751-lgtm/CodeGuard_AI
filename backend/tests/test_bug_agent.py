
from agents.bug_agent import analyze_bugs


def test_clean_code():
    code = """
def add_numbers(a, b):
    return a + b

print(add_numbers(5, 10))
"""
    assert analyze_bugs(code) == []


def test_unused_variable():
    code = """
def calculate():
    x = 10
    unused = 50
    return x
"""
    results = analyze_bugs(code)
    assert any(issue["issue"] == "W0612" for issue in results)


def test_syntax_error():
    code = """
def hello():
    print("Hello"
"""
    results = analyze_bugs(code)
    assert any(issue["issue"] == "Syntax Error" for issue in results)


def test_empty_code():
    assert analyze_bugs("") == []


def test_undefined_variable():
    code = """
def calculate():
    return x + 10
"""
    results = analyze_bugs(code)
    assert any(issue["issue"] == "E0602" for issue in results)


def test_multiple_issues():
    code = """
def calculate():
    unused = 10
    return x
"""
    results = analyze_bugs(code)
    issue_ids = [issue["issue"] for issue in results]

    assert "E0602" in issue_ids
    assert "W0612" in issue_ids


def test_division_by_zero():
    results = analyze_bugs("result = 10 / 0")
    assert any(issue["issue"] == "Division By Zero" for issue in results)


def test_string_integer_type_mismatch():
    code = 'age = "30"\ntotal = age + 5'
    results = analyze_bugs(code)
    assert any(issue["issue"] == "Type Mismatch" for issue in results)


def test_print_string_integer_type_mismatch():
    results = analyze_bugs('print("Age: " + 30)')
    assert any(issue["issue"] == "Type Mismatch" for issue in results)


def test_type_mismatch_inside_function():
    code = '''
def calculate():
    age = "30"
    return age + 5
'''
    results = analyze_bugs(code)
    assert any(issue["issue"] == "Type Mismatch" for issue in results)


def test_type_inference_does_not_leak_between_functions():
    code = '''
def first():
    age = "30"

def second():
    age = 30
    return age + 5
'''
    results = analyze_bugs(code)
    assert not any(issue["issue"] == "Type Mismatch" for issue in results)


def test_detects_zero_in_variable():
    code = """
x = 0
result = 10 / x
"""
    results = analyze_bugs(code)
    assert any(
        issue["issue"] == "Division By Zero"
        and issue["severity"] == "High"
        for issue in results
    )


def test_detects_zero_after_variable_reassignment():
    code = """
x = 10
x = 0
result = 5 / x
"""
    results = analyze_bugs(code)
    assert any(
        issue["issue"] == "Division By Zero"
        and issue["severity"] == "High"
        for issue in results
    )


def test_non_empty_list_does_not_report_division_by_zero():
    code = """
numbers = [1, 2]
result = 10 / len(numbers)
"""
    results = analyze_bugs(code)
    assert not any(
        issue["issue"] in ("Division By Zero", "Potential Division By Zero")
        for issue in results
    )


def test_empty_list_detects_division_by_zero():
    code = """
numbers = []
result = 10 / len(numbers)
"""
    results = analyze_bugs(code)
    assert any(
        issue["issue"] == "Division By Zero"
        and issue["severity"] == "High"
        for issue in results
    )
