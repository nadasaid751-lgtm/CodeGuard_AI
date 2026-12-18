
import ast
import json
import operator
import os
import subprocess
import sys
import tempfile

AGENT_NAME = "Bug Detective"
UNKNOWN = object()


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

    def infer_value(self, node):
        if node is None:
            return UNKNOWN

        if isinstance(node, ast.Constant):
            return node.value

        if isinstance(node, ast.Name):
            for scope in reversed(self.scope_stack):
                if node.id in scope:
                    return scope[node.id]
            return UNKNOWN

        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            values = [self.infer_value(item) for item in node.elts]
            if any(value is UNKNOWN for value in values):
                return UNKNOWN

            try:
                if isinstance(node, ast.List):
                    return list(values)
                if isinstance(node, ast.Tuple):
                    return tuple(values)
                return set(values)
            except (TypeError, ValueError):
                return UNKNOWN

        if isinstance(node, ast.Dict):
            keys = [self.infer_value(key) for key in node.keys]
            values = [self.infer_value(value) for value in node.values]

            if any(value is UNKNOWN for value in keys + values):
                return UNKNOWN

            try:
                return dict(zip(keys, values))
            except (TypeError, ValueError):
                return UNKNOWN

        if isinstance(node, ast.UnaryOp):
            value = self.infer_value(node.operand)

            if value is UNKNOWN:
                return UNKNOWN

            try:
                if isinstance(node.op, ast.USub):
                    return -value
                if isinstance(node.op, ast.UAdd):
                    return +value
                if isinstance(node.op, ast.Not):
                    return not value
            except (TypeError, ValueError):
                return UNKNOWN

        if isinstance(node, ast.BinOp):
            left = self.infer_value(node.left)
            right = self.infer_value(node.right)

            if left is UNKNOWN or right is UNKNOWN:
                return UNKNOWN

            operations = {
                ast.Add: operator.add,
                ast.Sub: operator.sub,
                ast.Mult: operator.mul,
                ast.Div: operator.truediv,
                ast.FloorDiv: operator.floordiv,
                ast.Mod: operator.mod,
            }

            operation = operations.get(type(node.op))

            if operation is None:
                return UNKNOWN

            allowed_types = (int, float, complex)

            if (
                not isinstance(left, allowed_types)
                or isinstance(left, bool)
                or not isinstance(right, allowed_types)
                or isinstance(right, bool)
            ):
                return UNKNOWN

            try:
                return operation(left, right)
            except (ArithmeticError, TypeError, ValueError):
                return UNKNOWN

        return UNKNOWN

    def infer_type(self, node):
        value = self.infer_value(node)

        if value is UNKNOWN:
            return None

        return type(value)

    def visit_Assign(self, node):
        value = self.infer_value(node.value)

        for target in node.targets:
            if isinstance(target, ast.Name):
                self.scope_stack[-1][target.id] = value

        self.generic_visit(node)

    def visit_AnnAssign(self, node):
        if isinstance(node.target, ast.Name):
            self.scope_stack[-1][node.target.id] = (
                self.infer_value(node.value)
            )

        self.generic_visit(node)

    def visit_AugAssign(self, node):
        if isinstance(node.target, ast.Name):
            old_value = self.infer_value(node.target)
            right_value = self.infer_value(node.value)

            operations = {
                ast.Add: operator.add,
                ast.Sub: operator.sub,
                ast.Mult: operator.mul,
                ast.Div: operator.truediv,
                ast.FloorDiv: operator.floordiv,
                ast.Mod: operator.mod,
            }

            operation = operations.get(type(node.op))
            new_value = UNKNOWN

            if (
                operation is not None
                and old_value is not UNKNOWN
                and right_value is not UNKNOWN
            ):
                try:
                    new_value = operation(old_value, right_value)
                except (ArithmeticError, TypeError, ValueError):
                    pass

            self.scope_stack[-1][node.target.id] = new_value

        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        for decorator in node.decorator_list:
            self.visit(decorator)

        for default in node.args.defaults + node.args.kw_defaults:
            if default is not None:
                self.visit(default)

        function_scope = {
            arg.arg: UNKNOWN
            for arg in (
                node.args.posonlyargs
                + node.args.args
                + node.args.kwonlyargs
            )
        }

        if node.args.vararg:
            function_scope[node.args.vararg.arg] = UNKNOWN

        if node.args.kwarg:
            function_scope[node.args.kwarg.arg] = UNKNOWN

        self.scope_stack.append(function_scope)

        for statement in node.body:
            self.visit(statement)

        self.scope_stack.pop()

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Lambda(self, node):
        function_scope = {
            arg.arg: UNKNOWN
            for arg in (
                node.args.posonlyargs
                + node.args.args
                + node.args.kwonlyargs
            )
        }

        self.scope_stack.append(function_scope)
        self.visit(node.body)
        self.scope_stack.pop()

    def visit_BinOp(self, node):
        if isinstance(node.op, (ast.Div, ast.FloorDiv)):
            divisor = self.infer_value(node.right)

            if (
                isinstance(divisor, (int, float, complex))
                and not isinstance(divisor, bool)
                and divisor == 0
            ):
                self.add_issue(
                    "Division By Zero",
                    node,
                    "High",
                    "The divisor is known to be zero and will raise "
                    "ZeroDivisionError.",
                    "Use a non-zero divisor or check the value before division."
                )

            elif (
                isinstance(node.right, ast.Call)
                and isinstance(node.right.func, ast.Name)
                and node.right.func.id == "len"
                and len(node.right.args) == 1
            ):
                collection = self.infer_value(node.right.args[0])

                if collection is not UNKNOWN:
                    try:
                        collection_length = len(collection)
                    except (TypeError, ValueError):
                        collection_length = None

                    if collection_length == 0:
                        self.add_issue(
                            "Division By Zero",
                            node,
                            "High",
                            "The collection is known to be empty, "
                            "so len() returns zero.",
                            "Check that the collection is not empty "
                            "before performing the division."
                        )

                    elif collection_length is None:
                        self.add_issue(
                            "Potential Division By Zero",
                            node,
                            "Medium",
                            "The length of the divisor collection "
                            "could not be determined.",
                            "Check that the collection is not empty "
                            "before performing the division."
                        )

                else:
                    self.add_issue(
                        "Potential Division By Zero",
                        node,
                        "Medium",
                        "The divisor uses len(), which may return zero "
                        "if the input collection is empty.",
                        "Check that the collection is not empty "
                        "before performing the division."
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

    except FileNotFoundError:
        return issues + [
            make_issue(
                "Pylint Error",
                0,
                "Unknown",
                "Pylint could not be found.",
                "Install Pylint using pip install pylint."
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
