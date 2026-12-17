
from agents.security_agent import analyze_security

tests = [
    {
        "name": "Normal Code",
        "code": """
x = 10
y = 20
print(x + y)
"""
    },
    {
        "name": "Subprocess Security",
        "code": """
import subprocess
subprocess.Popen("dir", shell=True)
"""
    },
    {
        "name": "Eval Security",
        "code": """
x = eval("2 + 2")
"""
    },
    {
        "name": "Empty Code",
        "code": ""
    },
    {
        "name": "Syntax Error",
        "code": """
if x > 5
    print(x)
"""
    }
]

for test in tests:
    print("\n" + "=" * 50)
    print("TEST:", test["name"])
    print("=" * 50)

    results = analyze_security(test["code"])

    if not results:
        print("No security issues found.")
    else:
        for issue in results:
            print("Agent:", issue["agent"])
            print("Issue:", issue["issue"])
            print("Line:", issue["line"])
            print("Severity:", issue["severity"])
            print("Description:", issue["description"])
            print("Suggestion:", issue["suggestion"])
