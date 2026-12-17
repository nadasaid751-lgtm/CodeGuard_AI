from agents.bug_agent import analyze_bugs
import json
# Test 1: Clean Python code
clean_code = """
def add_numbers(a, b):
    return a + b

print(add_numbers(5, 10))
"""
# Test 2: Unused variable
unused_code = """
def calculate():
    x = 10
    unused = 50
    return x
"""
# Test 3: Syntax Error
syntax_error_code = """
def hello():
    print("Hello"
"""
# Test 4: Empty code
empty_code = ""
# Test 5: Undefined variable
undefined_code = """
def calculate():
    return x + 10
"""
# Test 6: Multiple issues
multiple_issues_code = """
def calculate():
    unused = 10
    return x
"""
tests = [
    ("Clean Code", clean_code),
    ("Unused Variable", unused_code),
    ("Syntax Error", syntax_error_code),
    ("Empty Code", empty_code),
    ("Undefined Variable", undefined_code),
    ("Multiple Issues", multiple_issues_code)
]
for test_name, code in tests:
    print("\n" + "=" * 50)
    print(f"TEST: {test_name}")
    print("=" * 50)

    results = analyze_bugs(code)

    print(json.dumps(results, indent=4, ensure_ascii=False))