
import ast
import os
import tempfile

from pylint.lint import Run
from pylint.reporters import CollectingReporter

AGENT_NAME = "Code Quality Agent"

SUGGESTIONS = {
    "invalid-name": "Use a descriptive name that follows Python naming conventions (snake_case for variables/functions and PascalCase for classes).",
    "unused-variable": "Remove the variable if it is unnecessary, or use it where its value is needed.",
    "unused-import": "Remove the import if it is not needed.",
    "missing-module-docstring": "Add a module-level docstring explaining the purpose of this file.",
    "missing-function-docstring": "Add a docstring explaining what the function does, its parameters, and its return value.",
    "missing-class-docstring": "Add a docstring explaining the purpose and responsibility of the class.",
    "line-too-long": "Split the line into shorter, readable lines (commonly up to 79 characters).",
    "trailing-whitespace": "Remove unnecessary spaces or tabs from the end of the line.",
    "missing-final-newline": "Add a newline at the end of the file.",
    "multiple-statements": "Put each statement on its own line to improve readability.",
    "too-many-arguments": "Reduce the number of function parameters or group related values into a suitable object.",
    "too-many-locals": "Break the function into smaller functions or reduce the number of local variables.",
    "bare-except": "Catch a specific exception instead of using a bare except clause.",
    "unreachable": "Remove or move code that appears after a return, raise, break, or continue statement.",
    "mutable-default-argument": "Avoid mutable default values such as [] or {}. Use None and create the object inside the function.",
    "high-complexity": "Simplify the function by extracting helper functions and reducing nested conditions and branches.",
}


def _get_severity(category):
    if category in ("fatal", "error"):
        return "High"
    if category == "warning":
        return "Medium"
    return "Low"


def _make_issue(issue, line, severity, description, suggestion=None):
    """Create an issue using the agreed output schema."""
    return {
        "issue": str(issue),
        "line": int(line or 1),
        "severity": severity,
        "description": str(description),
        "suggestion": suggestion or SUGGESTIONS.get(
            str(issue),
            "Review this code and improve it according to Python best practices."
        ),
    }


def _severity_rank(severity):
    return {"Low": 1, "Medium": 2, "High": 3}.get(severity, 1)


class QualityASTVisitor(ast.NodeVisitor):
    def __init__(self):
        self.issues = []

    def add_issue(self, issue, node, description, severity="Medium"):
        """Add one AST issue with its source line."""
        self.issues.append(
            _make_issue(
                issue=issue,
                line=getattr(node, "lineno", 1),
                severity=severity,
                description=description,
            )
        )

    def visit_FunctionDef(self, node):
        if len(node.name) <= 1 and not node.name.startswith("_"):
            self.add_issue(
                "invalid-name",
                node,
                f"Function name '{node.name}' is too short to be descriptive.",
                "Low",
            )

        argument_count = (
            len(node.args.posonlyargs)
            + len(node.args.args)
            + len(node.args.kwonlyargs)
        )

        if node.args.vararg:
            argument_count += 1
        if node.args.kwarg:
            argument_count += 1

        if argument_count > 5:
            self.add_issue(
                "too-many-arguments",
                node,
                f"Function '{node.name}' has {argument_count} parameters; this may make it harder to use and maintain.",
                "Medium",
            )

        defaults = list(node.args.defaults) + [
            value for value in node.args.kw_defaults
            if value is not None
        ]

        for default in defaults:
            if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                self.add_issue(
                    "mutable-default-argument",
                    default,
                    f"Function '{node.name}' uses a mutable default argument.",
                    "Medium",
                )

        complexity = sum(
            isinstance(
                child,
                (
                    ast.If,
                    ast.For,
                    ast.AsyncFor,
                    ast.While,
                    ast.IfExp,
                    ast.ExceptHandler,
                    ast.With,
                    ast.AsyncWith,
                    ast.Match,
                ),
            )
            for child in ast.walk(node)
        )

        if complexity > 10:
            self.add_issue(
                "high-complexity",
                node,
                f"Function '{node.name}' has an estimated complexity of {complexity + 1}.",
                "Medium",
            )

        self._check_unreachable_in_body(node.body)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node):
        self.visit_FunctionDef(node)

    def visit_ClassDef(self, node):
        """Check class naming."""
        if not node.name[:1].isupper():
            self.add_issue(
                "invalid-name",
                node,
                f"Class name '{node.name}' should use PascalCase.",
                "Low",
            )

        self._check_unreachable_in_body(node.body)
        self.generic_visit(node)

    def visit_ExceptHandler(self, node):
        """Detect bare except clauses."""
        if node.type is None:
            self.add_issue(
                "bare-except",
                node,
                "A bare except clause catches almost every exception and can hide unexpected errors.",
                "Medium",
            )

        self.generic_visit(node)

    def _check_unreachable_in_body(self, statements):
        terminated = False

        for statement in statements:
            if terminated:
                self.add_issue(
                    "unreachable",
                    statement,
                    "This statement appears after a statement that ends the current code path.",
                    "Medium",
                )

            if isinstance(
                statement,
                (ast.Return, ast.Raise, ast.Break, ast.Continue)
            ):
                terminated = True

            elif isinstance(statement, ast.If):
                body_ends = self._block_terminates(statement.body)
                else_ends = (
                    bool(statement.orelse)
                    and self._block_terminates(statement.orelse)
                )

                if body_ends and else_ends:
                    terminated = True

    @staticmethod
    def _block_terminates(statements):
        if not statements:
            return False

        last = statements[-1]

        if isinstance(last, (ast.Return, ast.Raise, ast.Break, ast.Continue)):
            return True

        if isinstance(last, ast.If):
            return (
                QualityASTVisitor._block_terminates(last.body)
                and bool(last.orelse)
                and QualityASTVisitor._block_terminates(last.orelse)
            )

        return False

    def visit_Module(self, node):
        self._check_unreachable_in_body(node.body)
        self.generic_visit(node)

    def visit_If(self, node):
        self._check_unreachable_in_body(node.body)
        self._check_unreachable_in_body(node.orelse)
        self.generic_visit(node)

    def visit_For(self, node):
        self._check_unreachable_in_body(node.body)
        self.generic_visit(node)

    def visit_AsyncFor(self, node):
        self._check_unreachable_in_body(node.body)
        self.generic_visit(node)

    def visit_While(self, node):
        self._check_unreachable_in_body(node.body)
        self.generic_visit(node)

    def visit_Try(self, node):
        self._check_unreachable_in_body(node.body)
        self._check_unreachable_in_body(node.orelse)
        self._check_unreachable_in_body(node.finalbody)

        for handler in node.handlers:
            self._check_unreachable_in_body(handler.body)

        self.generic_visit(node)


def _find_function_name(tree, line):
    matches = []

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end_line = getattr(node, "end_lineno", node.lineno)

            if node.lineno <= line <= end_line:
                matches.append((end_line - node.lineno, node.name))

    return min(matches)[1] if matches else "Module level"


def _add_function_locations(issues, tree):
    for item in issues:
        item["function"] = _find_function_name(tree, item["line"])

    return issues


def _analyze_ast(tree):
    visitor = QualityASTVisitor()
    visitor.visit(tree)
    return visitor.issues


def _analyze_pylint(temp_file):
    reporter = CollectingReporter()

    rcfile = "/dev/null" if os.name != "nt" else "NUL"

    enabled_messages = (
        "invalid-name,unused-variable,unused-import,"
        "missing-module-docstring,missing-function-docstring,"
        "missing-class-docstring,line-too-long,trailing-whitespace,"
        "missing-final-newline,multiple-statements,too-many-arguments,"
        "too-many-locals,bare-except,unreachable"
    )

    arguments = [
        f"--rcfile={rcfile}",
        "--score=y",
        "--reports=n",
        "--persistent=n",
        "--jobs=1",
        "--disable=all",
        f"--enable={enabled_messages}",
        temp_file,
    ]

    result = Run(arguments, reporter=reporter, exit=False)
    pylint_score = getattr(result.linter.stats, "global_note", 0.0)

    issues = []

    for message in reporter.messages:
        symbol = (
            getattr(message, "symbol", None)
            or getattr(message, "msg_id", "pylint-message")
        )
        category = getattr(message, "category", "convention")
        line = getattr(message, "line", 1)
        description = getattr(message, "msg", str(message))

        issues.append(
            _make_issue(
                issue=symbol,
                line=line,
                severity=_get_severity(category),
                description=description,
            )
        )

    return float(pylint_score), issues


def _merge_issues(ast_issues, pylint_issues):
    merged = {}

    for item in ast_issues + pylint_issues:
        key = (item["issue"], item["line"])

        if key not in merged:
            merged[key] = dict(item)
            continue

        current = merged[key]

        if _severity_rank(item["severity"]) > _severity_rank(current["severity"]):
            current["severity"] = item["severity"]

        if len(item["description"]) > len(current["description"]):
            current["description"] = item["description"]

        if item["suggestion"] and len(item["suggestion"]) > len(current["suggestion"]):
            current["suggestion"] = item["suggestion"]

    return sorted(
        merged.values(),
        key=lambda issue: (issue["line"], issue["issue"])
    )


def _calculate_score(pylint_score, ast_issues, merged_issues):
    """Calculate a balanced score using Pylint and detected issue severity."""

    penalties = {
        "Low": 0.25,
        "Medium": 1.0,
        "High": 2.0,
    }

    total_penalty = sum(
        penalties.get(item["severity"], 0.25)
        for item in merged_issues
    )

    total_penalty = min(total_penalty, 8.0)
    issue_score = max(2.0, 10.0 - total_penalty)

    try:
        pylint_score = float(pylint_score)
    except (TypeError, ValueError):
        pylint_score = 0.0

    pylint_score = max(0.0, min(10.0, pylint_score))

    final_score = (pylint_score * 0.6) + (issue_score * 0.4)

    return round(max(0.0, min(10.0, final_score)), 2)


def analyze_quality(code):
    if not isinstance(code, str) or not code.strip():
        return {
            "agent": AGENT_NAME,
            "error": "Please provide valid, non-empty Python code.",
        }

    try:
        syntax_tree = ast.parse(code)

    except SyntaxError as error:
        return {
            "agent": AGENT_NAME,
            "error": (
                f"Syntax Error on line {error.lineno}: "
                f"{error.msg}"
            ),
        }

    temp_file = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".py",
            encoding="utf-8",
            newline="\n",
            delete=False,
        ) as temporary:
            temporary.write(code)
            temp_file = temporary.name

        ast_issues = _analyze_ast(syntax_tree)
        pylint_score, pylint_issues = _analyze_pylint(temp_file)

        all_issues = _merge_issues(ast_issues, pylint_issues)
        all_issues = _add_function_locations(all_issues, syntax_tree)

        score = _calculate_score(
            pylint_score,
            ast_issues,
            all_issues
        )

        return {
            "agent": AGENT_NAME,
            "score": score,
            "issues": all_issues,
        }

    except Exception as error:
        return {
            "agent": AGENT_NAME,
            "error": f"Quality analysis failed: {type(error).__name__}: {error}",
        }

    finally:
        if temp_file and os.path.exists(temp_file):
            try:
                os.remove(temp_file)
            except OSError:
                pass
