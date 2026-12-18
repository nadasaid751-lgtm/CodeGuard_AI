
import ast
import json
import subprocess
import tempfile
import os
import sys


def analyze_security(code):
    """
    Analyze Python code using Bandit.
    The submitted code is analyzed, never executed.
    """

    # 1. Check empty input
    if not isinstance(code, str) or not code.strip():
        return []

    # 2. Check Python syntax
    try:
        ast.parse(code)

    except SyntaxError as error:
        return [{
            "agent": "Security Agent",
            "issue": "Syntax Error",
            "line": error.lineno or 0,
            "severity": "Info",
            "description": str(error.msg),
            "suggestion": "Fix the Python syntax error before security analysis."
        }]

    temp_path = None

    try:
        # 3. Create temporary Python file
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".py",
            encoding="utf-8",
            delete=False
        ) as temp_file:

            temp_file.write(code)
            temp_path = temp_file.name

        # 4. Run Bandit scanner
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "bandit",
                "-f",
                "json",
                "-q",
                temp_path
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False
        )

        # 5. Handle Bandit errors
        if result.returncode not in (0, 1):
            return [{
                "agent": "Security Agent",
                "issue": "Scanner Error",
                "line": 0,
                "severity": "Error",
                "description": (
                    result.stderr.strip()
                    or "Bandit could not complete the analysis."
                ),
                "suggestion": "Check Bandit installation and try again."
            }]

        # 6. Read JSON report
        report = json.loads(result.stdout)

        findings = report.get("results", [])
        security_issues = []

        # 7. Process detected security issues
        for finding in findings:

            test_id = finding.get("test_id", "")

            issue_name = finding.get(
                "test_name",
                "Security Issue"
            )

            severity = finding.get(
                "issue_severity",
                "LOW"
            ).capitalize()

            confidence = finding.get(
                "issue_confidence",
                "LOW"
            ).capitalize()

            description = finding.get(
                "issue_text",
                "Potential security issue detected."
            )

            line = finding.get("line_number", 0)

            # 8. Generate specific suggestions
            if test_id == "B602":
                suggestion = (
                    "Avoid shell=True when possible. "
                    "Use subprocess arguments as a list."
                )

            elif test_id == "B307":
                suggestion = (
                    "Avoid eval() with untrusted input. "
                    "Use ast.literal_eval() for safe literal "
                    "parsing when appropriate."
                )

            elif test_id == "B105":
                suggestion = (
                    "Avoid hardcoded passwords or secrets. "
                    "Use environment variables or a secure "
                    "secrets manager."
                )

            elif test_id == "B404":
                suggestion = (
                    "Review subprocess usage and make sure "
                    "process execution is necessary and safely handled."
                )

            elif test_id == "B607":
                suggestion = (
                    "Use a trusted executable path instead of "
                    "relying on a partial executable path."
                )

            elif test_id == "B603":
                suggestion = (
                    "Review the subprocess command and ensure "
                    "all arguments are safely controlled."
                )

            elif test_id == "B605":
                suggestion = (
                    "Avoid starting processes through a shell "
                    "when a safer alternative is available."
                )

            else:
                suggestion = (
                    "Review this code pattern and follow "
                    "secure Python programming practices."
                )

            # 9. Add result using the team's standard format
            security_issues.append({
                "agent": "Security Agent",
                "issue": issue_name,
                "line": line,
                "severity": severity,
                "description": (
                    f"{description} "
                    f"(Confidence: {confidence})"
                ),
                "suggestion": suggestion
            })

        return security_issues

    except subprocess.TimeoutExpired:
        return [{
            "agent": "Security Agent",
            "issue": "Analysis Timeout",
            "line": 0,
            "severity": "Error",
            "description": "Bandit analysis exceeded 30 seconds.",
            "suggestion": "Try analyzing a smaller Python file."
        }]

    except FileNotFoundError:
        return [{
            "agent": "Security Agent",
            "issue": "Scanner Not Found",
            "line": 0,
            "severity": "Error",
            "description": "Bandit could not be found.",
            "suggestion": "Install Bandit using pip install bandit."
        }]

    except json.JSONDecodeError:
        return [{
            "agent": "Security Agent",
            "issue": "Invalid Scanner Output",
            "line": 0,
            "severity": "Error",
            "description": "Could not parse Bandit's JSON report.",
            "suggestion": "Check Bandit's installation and output."
        }]

    except Exception as error:
        return [{
            "agent": "Security Agent",
            "issue": "Unexpected Error",
            "line": 0,
            "severity": "Error",
            "description": str(error),
            "suggestion": "Check the input and try again."
        }]

    finally:
        # 10. Delete temporary file
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass
