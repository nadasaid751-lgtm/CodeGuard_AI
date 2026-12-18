
import ast
import json
import subprocess
import sys
import tempfile
import os

AGENT_NAME = "Bug Detective"


def make_issue(issue, line, severity, description, suggestion):
    return {
        "agent": AGENT_NAME,
        "issue": issue,
        "line": line,
        "severity": severity,
        "description": description,
        "suggestion": suggestion
    }


class BugVisitor(ast.NodeVisitor):
    def __init__(self):
        self.issues = []
        self.scope_stack = [{}]

    def add_issue(self, issue, node, severity, description, suggestion):
        self.issues.append(
            make_issue(
                issue,
                getattr(node, "lineno", 1),
                severity,
                description,
                suggestion
            )
        )

    def infer_type(self, node):
        if isinstance(node, ast.Constant):
            return type(node.value)

        if isinstance(node, ast.Name):
            for scope in reversed(self.scope_stack):
                if node.id in scope:
                    return scope[node.id]

        return None

    def visit_Assign(self, node):
        value_type = self.infer_type(node.value)

        for target in node.targets:
            if isinstance(target, ast.Name):
                self.scope_stack[-1][target.id] = value_type

        self.generic_visit(node)

    def visit_AnnAssign(self, node):
        if isinstance(node.target, ast.Name):
            self.scope_stack[-1][node.target.id] = self.infer_type(node.value)

        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        for decorator in node.decorator_list:
            self.visit(decorator)

        for default in node.args.defaults + node.args.kw_defaults:
            if default is not None:
                self.visit(default)

        self.scope_stack.append({
            arg.arg: None
            for arg in (
                node.args.posonlyargs
                + node.args.args
                + node.args.kwonlyargs
            )
        })

        for statement in node.body:
            self.visit(statement)

        self.scope_stack.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Lambda(self, node):
        self.scope_stack.append({
            arg.arg: None
            for arg in (
                node.args.posonlyargs
                + node.args.args
                + node.args.kwonlyargs
            )
        })

        self.visit(node.body)
        self.scope_stack.pop()

    def visit_BinOp(self, node):
        if isinstance(node.op, (ast.Div, ast.FloorDiv)):

            # Detect division by a constant zero
            if (
                isinstance(node.right, ast.Constant)
                and isinstance(node.right.value, (int, float, complex))
                and not isinstance(node.right.value, bool)
                and node.right.value == 0
            ):
                self.add_issue(
                    "Division By Zero",
                    node,
                    "High",
                    "Division by a constant zero will raise ZeroDivisionError.",
                    "Use a non-zero divisor or check the value before division."
                )

            # Detect possible division by zero when using len()
            elif (
                isinstance(node.right, ast.Call)
                and isinstance(node.right.func, ast.Name)
                and node.right.func.id == "len"
            ):
                self.add_issue(
                    "Potential Division By Zero",
                    node,
                    "Medium",
                    "The divisor uses len(), which may return zero "
                    "if the input collection is empty.",
                    "Check that the collection is not empty before "
                    "performing the division."
                )

        if isinstance(node.op, ast.Add):
            left_type = self.infer_type(node.left)
            right_type = self.infer_type(node.right)
            numeric_types = (int, float, complex)

            if (
                left_type is str and right_type in numeric_types
            ) or (
                right_type is str and left_type in numeric_types
            ):
                self.add_issue(
                    "Type Mismatch",
                    node,
                    "High",
                    "Cannot concatenate a string and a number using '+'.",
                    "Convert the number to a string or use an f-string."
                )

        self.generic_visit(node)


def analyze_bugs(code):
    if not isinstance(code, str) or not code.strip():
        return []

    issues = []

    try:
        tree = ast.parse(code)

    except SyntaxError as error:
        return [
            make_issue(
                "Syntax Error",
                error.lineno or 1,
                "High",
                error.msg,
                "Fix the syntax error before analyzing the code."
            )
        ]

    except Exception as error:
        return [
            make_issue(
                "Analysis Error",
                0,
                "Unknown",
                str(error),
                "Check the submitted Python code."
            )
        ]

    visitor = BugVisitor()
    visitor.visit(tree)
    issues.extend(visitor.issues)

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
            return issues + [
                make_issue(
                    "Pylint Error",
                    0,
                    "Unknown",
                    result.stderr.strip() or "Pylint failed.",
                    "Check the Pylint installation and try again."
                )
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

        suggestions = {
            "unused-variable": "Remove the unused variable or use it.",
            "undefined-variable": "Define the variable before using it.",
            "unused-import": "Remove the unused import.",
            "redefined-outer-name": "Use a different variable name.",
            "undefined-function": "Check the function name or define it."
        }

        for message in messages:
            issues.append(
                make_issue(
                    message.get("message-id", "Code Issue"),
                    message.get("line", 0),
                    severity_map.get(
                        message.get("type", "").lower(),
                        "Low"
                    ),
                    message.get("message", ""),
                    suggestions.get(
                        message.get("symbol", ""),
                        "Review this issue and fix the reported problem."
                    )
                )
            )

        unique_issues = []
        seen = set()

        for issue in issues:
            key = (
                issue["issue"],
                issue["line"],
                issue["description"]
            )

            if key not in seen:
                seen.add(key)
                unique_issues.append(issue)

        return unique_issues

    except subprocess.TimeoutExpired:
        return issues + [
            make_issue(
                "Analysis Timeout",
                0,
                "Unknown",
                "Pylint analysis exceeded the time limit.",
                "Try analyzing a smaller code sample."
            )
        ]

    except json.JSONDecodeError:
        return issues + [
            make_issue(
                "Output Parsing Error",
                0,
                "Unknown",
                "Could not parse Pylint results.",
                "Check the Pylint output."
            )
        ]

    except Exception as error:
        return issues + [
            make_issue(
                "Analysis Error",
                0,
                "Unknown",
                str(error),
                "Check the analysis environment."
            )
        ]

    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass
