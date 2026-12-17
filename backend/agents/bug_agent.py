import ast
import json
import subprocess
import sys
import tempfile
import os

AGENT_NAME = "Bug Detective"
def analyze_bugs(code):
    """
    Analyze Python code and detect potential bugs.

    Args:
        code (str): Python source code.

    Returns:
        list: Detected issues in a unified format.
    """

    issues = []
    if not isinstance(code, str) or not code.strip():
        return []

    try:
        ast.parse(code)

    except SyntaxError as error:
        return [
            {
                "agent": AGENT_NAME,
                "issue": "Syntax Error",
                "line": error.lineno or 1,
                "severity": "High",
                "description": error.msg,
                "suggestion": "Fix the syntax error before analyzing the code."
            }
        ]

    except Exception as error:
        return [
            {
                "agent": AGENT_NAME,
                "issue": "Analysis Error",
                "line": 0,
                "severity": "Unknown",
                "description": str(error),
                "suggestion": "Check the submitted Python code."
            }
        ]
    temp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".py",
            encoding="utf-8",
            delete=False
        ) as temp_file:
            temp_file.write(code)
            temp_path = temp_file.name
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pylint",
                "--output-format=json",
                "--score=n",
                "--disable=all",
                "--enable=E,F,W",
                temp_path
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30
        )

        if result.returncode & 32:
         return [
        {
            "agent": AGENT_NAME,
            "issue": "Pylint Error",
            "line": 0,
            "severity": "Unknown",
            "description": result.stderr.strip() or "Pylint failed.",
            "suggestion": "Check the Pylint installation and try again."
        }
    ]
        messages = json.loads(result.stdout or "[]")

        severity_map = {
            "error": "High",
            "fatal": "High",
            "warning": "Medium",
            "refactor": "Low",
            "convention": "Low",
            "info": "Low"
        }

        for message in messages:

            issues.append({
                "agent": AGENT_NAME,
                "issue": message.get("message-id", "Code Issue"),
                "line": message.get("line", 0),
                "severity": severity_map.get(
                    message.get("type", "").lower(),
                    "Low"
                ),
                "description": message.get("message", ""),
                "suggestion": {
                    "unused-variable": "Remove the unused variable or use it in your code.",
                    "undefined-variable": "Define the variable before using it.",
                    "unused-import": "Remove the unused import.",
                    "redefined-outer-name": "Use a different variable name.",
                    "undefined-function": "Check the function name or define the function.",
                }.get(
                    message.get("symbol", ""),
                    "Review this issue and fix the reported problem."
                )      })

        return issues

    except subprocess.TimeoutExpired:
        return [
            {
                "agent": AGENT_NAME,
                "issue": "Analysis Timeout",
                "line": 0,
                "severity": "Unknown",
                "description": "Pylint analysis exceeded the time limit.",
                "suggestion": "Try analyzing a smaller code sample."
            }
        ]

    except json.JSONDecodeError:
        return [
            {
                "agent": AGENT_NAME,
                "issue": "Output Parsing Error",
                "line": 0,
                "severity": "Unknown",
                "description": "Could not parse Pylint results.",
                "suggestion": "Check the Pylint output."
            }
        ]

    except Exception as error:
        return [
            {
                "agent": AGENT_NAME,
                "issue": "Analysis Error",
                "line": 0,
                "severity": "Unknown",
                "description": str(error),
                "suggestion": "Check the analysis environment."
            }
        ]

    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass