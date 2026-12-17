"""
Optimization Agent - CodeGuard AI (Task 4)

Analyzes Python source code with the `ast` module (static analysis only,
the user's code is NEVER executed) and suggests safe optimizations.

Public API (do not rename):
    analyze_optimization(code: str) -> list[dict]

Each result dict has the agreed keys:
    agent, issue, line, severity, description, suggestion, optimized_code (optional)

Rules implemented:
    1. loop_append_to_comprehension : `x = []` + `for ...: x.append(...)`  -> list comprehension
    2. repeated_pure_call           : same pure str-method call repeated   -> store in a variable
    3. constant_expression          : arithmetic on constants (10 * 2)     -> use the value
"""

import ast
import operator

AGENT_NAME = "Optimization Agent"

# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def _make_issue(issue, line, severity, description, suggestion, optimized_code=None):
    """Build one result dict in the team's agreed format."""
    item = {
        "agent": AGENT_NAME,
        "issue": issue,
        "line": line,
        "severity": severity,
        "description": description,
        "suggestion": suggestion,
    }
    if optimized_code:
        item["optimized_code"] = optimized_code
    return item


def _names_loaded(nodes):
    """Return the set of variable names read anywhere inside the given nodes."""
    names = set()
    for node in nodes:
        for child in ast.walk(node):
            if isinstance(child, ast.Name):
                names.add(child.id)
    return names


def _target_names(target):
    """Names bound by a for-loop target (handles tuple unpacking)."""
    return {n.id for n in ast.walk(target) if isinstance(n, ast.Name)}


# --------------------------------------------------------------------------
# Rule 1: loop + append  ->  list comprehension
# --------------------------------------------------------------------------


def _append_call(stmt, list_name):
    """If stmt is `list_name.append(expr)` return expr node, else None."""
    if not (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call)):
        return None
    call = stmt.value
    func = call.func
    if (
        isinstance(func, ast.Attribute)
        and func.attr == "append"
        and isinstance(func.value, ast.Name)
        and func.value.id == list_name
        and len(call.args) == 1
        and not call.keywords
        and not isinstance(call.args[0], ast.Starred)
    ):
        return call.args[0]
    return None


def _check_loop_append(tree):
    results = []
    for parent in ast.walk(tree):
        # every node that holds a list of statements: module, function, if, for...
        for field in ("body", "orelse", "finalbody"):
            stmts = getattr(parent, field, None)
            if not isinstance(stmts, list):
                continue
            for i in range(1, len(stmts)):
                prev, loop = stmts[i - 1], stmts[i]

                # previous statement must be:  name = []
                if not (
                    isinstance(prev, ast.Assign)
                    and len(prev.targets) == 1
                    and isinstance(prev.targets[0], ast.Name)
                    and isinstance(prev.value, ast.List)
                    and not prev.value.elts
                ):
                    continue
                list_name = prev.targets[0].id

                # then a plain for loop (no else) with exactly one statement
                if not (isinstance(loop, ast.For) and not loop.orelse and len(loop.body) == 1):
                    continue

                inner = loop.body[0]
                condition = None
                # optional single `if cond:` (without else) wrapping the append
                if isinstance(inner, ast.If) and not inner.orelse and len(inner.body) == 1:
                    condition = inner.test
                    inner = inner.body[0]

                element = _append_call(inner, list_name)
                if element is None:
                    continue

                # Safety: the list must not be read inside the loop (would change result)
                used_inside = _names_loaded([loop.iter, element] + ([condition] if condition else []))
                if list_name in used_inside:
                    continue

                # Safety: a comprehension does not leak its loop variable. If the
                # loop variable is used after the loop, the rewrite would break it.
                later = _names_loaded(stmts[i + 1:])
                if _target_names(loop.target) & later:
                    continue

                target = ast.unparse(loop.target)
                iterable = ast.unparse(loop.iter)
                elem_src = ast.unparse(element)
                cond_src = f" if {ast.unparse(condition)}" if condition is not None else ""
                results.append(
                    _make_issue(
                        "Unnecessary loop for list creation",
                        prev.lineno,
                        "Low",
                        "A list is created using a loop and append",
                        "Consider using list comprehension (shorter and easier to read)",
                        f"{list_name} = [{elem_src} for {target} in {iterable}{cond_src}]",
                    )
                )
    return results


# --------------------------------------------------------------------------
# Rule 2: repeated identical pure calls
# --------------------------------------------------------------------------

# Only side-effect-free str methods are considered, so the suggestion can never
# change the program's behaviour.
_PURE_METHODS = {
    "upper", "lower", "title", "capitalize", "casefold", "swapcase",
    "strip", "lstrip", "rstrip", "split", "rsplit", "splitlines",
    "replace", "join", "format", "encode", "isdigit", "isalpha", "isalnum",
    "startswith", "endswith", "count", "find", "index",
}


def _is_simple_pure_call(node):
    """name.method(<constants only>) where method is a known pure str method."""
    if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
        return False
    if node.func.attr not in _PURE_METHODS:
        return False
    if not isinstance(node.func.value, ast.Name):
        return False
    return all(isinstance(a, ast.Constant) for a in node.args) and all(
        isinstance(k.value, ast.Constant) for k in node.keywords
    )


def _assigned_names(nodes):
    """Names (re)assigned inside the given nodes."""
    names = set()
    for node in nodes:
        for child in ast.walk(node):
            if isinstance(child, ast.Name) and isinstance(child.ctx, (ast.Store, ast.Del)):
                names.add(child.id)
    return names


def _check_repeated_calls(tree):
    results = []
    # Look at each block of statements separately (module body, function body, ...)
    scopes = [tree] + [
        n for n in ast.walk(tree)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    for scope in scopes:
        seen = {}
        # Only the statements directly in this scope (not nested functions)
        for stmt in scope.body:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            for node in ast.walk(stmt):
                if _is_simple_pure_call(node):
                    seen.setdefault(ast.unparse(node), []).append(node)

        for key, nodes in seen.items():
            if len(nodes) < 2:
                continue
            receiver = nodes[0].func.value.id
            lines = sorted(n.lineno for n in nodes)
            first, last = lines[0], lines[-1]
            # Safety: if the receiver variable is re-assigned between occurrences,
            # the calls may legitimately return different values.
            between = [
                s for s in scope.body
                if hasattr(s, "lineno") and first <= s.lineno <= last
            ]
            reassigned = receiver in _assigned_names(between)
            if reassigned:
                continue
            results.append(
                _make_issue(
                    "Repeated operation",
                    first,
                    "Low",
                    f"'{key}' is computed {len(nodes)} times with the same input",
                    "Store the result in a variable once and reuse it",
                    f"value = {key}",
                )
            )
    return results


# --------------------------------------------------------------------------
# Rule 3: constant arithmetic
# --------------------------------------------------------------------------

_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}


def _fold(node):
    """
    Evaluate an expression made ONLY of numeric constants and + - * / // % **.
    Done manually (no eval/exec). Raises ValueError if it is not foldable.
    """
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError("not numeric")
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        value = _fold(node.operand)
        return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        left, right = _fold(node.left), _fold(node.right)
        if isinstance(node.op, ast.Pow) and (abs(right) > 100 or abs(left) > 10**6):
            raise ValueError("power too large")  # avoid huge numbers
        try:
            return _OPS[type(node.op)](left, right)
        except ArithmeticError as exc:  # division by zero etc.
            raise ValueError(str(exc)) from exc
    raise ValueError("not foldable")


def _check_constant_ops(tree):
    results = []

    def visit(node):
        if isinstance(node, ast.BinOp):
            try:
                value = _fold(node)
            except ValueError:
                value = None
            if value is not None:
                # report the whole constant expression once, don't look inside it
                expr = ast.unparse(node)
                results.append(
                    _make_issue(
                        "Constant expression",
                        node.lineno,
                        "Low",
                        f"'{expr}' always evaluates to the same value ({value})",
                        "Consider writing the computed value directly if it fits the context "
                        "(or keep the expression if it makes the intent clearer)",
                        str(value),
                    )
                )
                return
        for child in ast.iter_child_nodes(node):
            visit(child)

    visit(tree)
    return results


# --------------------------------------------------------------------------
# Public function
# --------------------------------------------------------------------------

_RULES = (_check_loop_append, _check_repeated_calls, _check_constant_ops)


def analyze_optimization(code):
    """
    Analyze Python source code (a string) and return a list of optimization
    suggestions. Returns [] if there is nothing to suggest or the code is empty.
    The code is parsed only; it is never executed.
    """
    try:
        if not isinstance(code, str) or not code.strip():
            return []

        try:
            tree = ast.parse(code)
        except SyntaxError as err:
            return [
                _make_issue(
                    "Syntax Error",
                    err.lineno,
                    "High",
                    f"Code has a syntax error: {err.msg}",
                    "Fix the syntax error first, then run the optimization analysis again",
                )
            ]
        except (ValueError, RecursionError, MemoryError) as err:
            return [
                _make_issue(
                    "Analysis Error",
                    None,
                    "Low",
                    f"Could not parse the code: {err}",
                    "Check the input code and try again",
                )
            ]

        results = []
        for rule in _RULES:
            try:
                results.extend(rule(tree))
            except Exception as err:  # one broken rule must not kill the agent
                results.append(
                    _make_issue(
                        "Analysis Error",
                        None,
                        "Low",
                        f"Rule {rule.__name__} failed: {err}",
                        "Report this to the Optimization Agent owner",
                    )
                )
        return sorted(results, key=lambda r: r["line"] or 0)

    except Exception as err:  # last safety net
        return [
            _make_issue(
                "Analysis Error",
                None,
                "Low",
                f"Unexpected error: {err}",
                "Check the input code and try again",
            )
        ]


if __name__ == "__main__":
    import json

    demo_cases = {
        "1) loop + append": (
            "numbers = []\n\nfor i in range(10):\n    numbers.append(i * 2)\n"
        ),
        "2) clean code": "def calculate_sum(a, b):\n    return a + b\n",
        "3) repeated operation": (
            'message = "hello world"\n\nprint(message.upper())\nprint(message.upper())\n'
        ),
        "4) constant expression": "result = 10 * 2\n",
        "5) syntax error": "def f(:\n    pass\n",
        "6) empty code": "",
    }
    for title, source in demo_cases.items():
        print(f"=== {title} ===")
        print(json.dumps(analyze_optimization(source), indent=2, ensure_ascii=False))
        print()
