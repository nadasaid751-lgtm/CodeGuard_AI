
"""
Static Python Code Fixer - CodeGuard AI

Applies conservative, deterministic fixes to Python source code using AST
analysis without executing submitted code.
"""

import ast
import math
import operator
import re
import shlex


_SECRET_NAME_RE = re.compile(
    r"^(?:password|passwd|pwd|secret|api_key|apikey|access_token|auth_token|token)$",
    re.IGNORECASE,
)

_SUBPROCESS_FUNCS = {"call", "run", "Popen", "check_call", "check_output"}
_SHELL_META_RE = re.compile(r"[|;&><`$*?\~\n]")

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_COLON_HEADER_RE = re.compile(
    r"^(\s*(?:async\s+def|def|class|if|elif|else|for|async\s+for|while|try|except|finally|with|async\s+with)\b[^#\n]*?)(\s*(?:#.*)?)$"
)


def _is_pure_literal_expr(node):
    """Return True if evaluating node has no side effects."""
    if isinstance(node, ast.Constant):
        return True

    if isinstance(node, ast.Name):
        return isinstance(node.ctx, ast.Load)

    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return all(_is_pure_literal_expr(el) for el in node.elts)

    if isinstance(node, ast.Dict):
        return all(
            (key is None or _is_pure_literal_expr(key))
            and _is_pure_literal_expr(value)
            for key, value in zip(node.keys, node.values)
        )

    if isinstance(node, ast.UnaryOp) and isinstance(
        node.op, (ast.UAdd, ast.USub, ast.Not)
    ):
        return _is_pure_literal_expr(node.operand)

    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        return (
            _is_pure_literal_expr(node.left)
            and _is_pure_literal_expr(node.right)
        )

    return False


def _fold_const(node):
    """Evaluate a restricted numeric constant expression."""
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(
            node.value, (int, float)
        ):
            raise ValueError("not numeric")

        return node.value

    if isinstance(node, ast.UnaryOp) and isinstance(
        node.op, (ast.USub, ast.UAdd)
    ):
        value = _fold_const(node.operand)
        result = -value if isinstance(node.op, ast.USub) else value

    elif isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left = _fold_const(node.left)
        right = _fold_const(node.right)

        if isinstance(node.op, ast.Pow):
            if abs(right) > 100 or abs(left) > 10**6:
                raise ValueError("too large")

        result = _BIN_OPS[type(node.op)](left, right)

    else:
        raise ValueError("not foldable")

    if isinstance(result, float) and not math.isfinite(result):
        raise ValueError("non-finite result")

    if isinstance(result, int) and result.bit_length() > 4096:
        raise ValueError("integer result too large")

    return result


def _try_fix_missing_colons(code):
    """Try inserting a missing colon on block header lines."""
    lines = code.splitlines(keepends=True)
    changes = []

    for _ in range(5):
        try:
            ast.parse("".join(lines))
            return "".join(lines), changes

        except SyntaxError as err:
            idx = (err.lineno or 1) - 1

            if not (0 <= idx < len(lines)):
                break

            line_no_nl = lines[idx].rstrip("\r\n")
            newline = lines[idx][len(line_no_nl):]

            match = _COLON_HEADER_RE.match(line_no_nl)

            if not match:
                break

            head = match.group(1).rstrip()
            comment = match.group(2)

            if head.endswith(":"):
                break

            lines[idx] = f"{head}:{comment}{newline}"

            changes.append({
                "rule": "missing_colon",
                "line": err.lineno or (idx + 1),
                "summary_en": (
                    f"Added missing ':' on line {err.lineno or (idx + 1)}."
                ),
                "summary_ar": (
                    f"تمت إضافة النقطتين (:) المفقودتين في السطر "
                    f"{err.lineno or (idx + 1)}."
                ),
            })

    return "".join(lines), changes


def _has_import(tree, module_name):
    for node in tree.body:
        if isinstance(node, ast.Import):
            if any(
                alias.name == module_name
                and (alias.asname is None or alias.asname == module_name)
                for alias in node.names
            ):
                return True

    return False


def _subprocess_aliases(tree):
    """Return subprocess module and directly imported function aliases."""
    module_names = set()
    function_names = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "subprocess":
                    module_names.add(alias.asname or "subprocess")

        elif isinstance(node, ast.ImportFrom) and node.module == "subprocess":
            for alias in node.names:
                if alias.name in _SUBPROCESS_FUNCS:
                    function_names.add(alias.asname or alias.name)

    return module_names, function_names


def _flatten_add_parts(node):
    """Flatten a + b + c expressions into AST nodes."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _flatten_add_parts(node.left)
        right = _flatten_add_parts(node.right)

        if left is not None and right is not None:
            return left + right

        return None

    return [node]


def _safe_subprocess_arg_list(cmd_node, source):
    """
    Convert only simple command expressions into argument source strings.
    Return None when the expression cannot be conservatively decomposed.
    """
    parts = _flatten_add_parts(cmd_node)

    if not parts or not isinstance(parts[0], ast.Constant):
        return None

    args_out = []

    for idx, part in enumerate(parts):
        if isinstance(part, ast.Constant) and isinstance(part.value, str):
            text = part.value

            if _SHELL_META_RE.search(text):
                return None

            if idx > 0 and not isinstance(parts[idx - 1], ast.Constant):
                if not text[:1].isspace():
                    return None

            if idx < len(parts) - 1 and not isinstance(
                parts[idx + 1], ast.Constant
            ):
                if not text[-1:].isspace():
                    return None

            try:
                tokens = shlex.split(text)
            except ValueError:
                return None

            args_out.extend(repr(token) for token in tokens)

        elif isinstance(part, (ast.Name, ast.Attribute, ast.Subscript)):
            if idx > 0 and not isinstance(parts[idx - 1], ast.Constant):
                return None

            segment = ast.get_source_segment(source, part)

            if not segment:
                return None

            args_out.append(segment)

        else:
            return None

    return args_out if args_out else None


def _line_offset_table(text):
    """Return character offsets where each line begins."""
    offsets = [0]

    for index, char in enumerate(text):
        if char == "\n":
            offsets.append(index + 1)

    return offsets


def _byte_col_to_char_col(line, byte_col):
    """Convert an AST UTF-8 byte column offset to a character offset."""
    encoded = line.encode("utf-8")

    if byte_col < 0 or byte_col > len(encoded):
        raise ValueError("Invalid AST column offset")

    try:
        return len(encoded[:byte_col].decode("utf-8"))
    except UnicodeDecodeError as exc:
        raise ValueError("AST column is not on a UTF-8 boundary") from exc


def _abs_pos(text, offsets, lineno, col_offset):
    """Convert AST line and UTF-8 byte column into a source character index."""
    if lineno < 1 or lineno > len(offsets):
        raise ValueError("Invalid AST line number")

    line_start = offsets[lineno - 1]

    if lineno < len(offsets):
        line_end = offsets[lineno] - 1
    else:
        line_end = len(text)

    line = text[line_start:line_end]
    char_col = _byte_col_to_char_col(line, col_offset)

    return line_start + char_col


def _span(text, offsets, node):
    return (
        _abs_pos(text, offsets, node.lineno, node.col_offset),
        _abs_pos(text, offsets, node.end_lineno, node.end_col_offset),
    )


def _line_indent(text, lineno):
    lines = text.splitlines()

    if 1 <= lineno <= len(lines):
        line = lines[lineno - 1]
        return line[:len(line) - len(line.lstrip(" \t"))]

    return ""


def _collect_loaded_names(root):
    loaded = set()

    for node in ast.walk(root):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            loaded.add(node.id)

    return loaded


def _collect_unused_imports(tree):
    """Find unused top-level imports without changing the source."""
    loaded = _collect_loaded_names(tree)
    removals = []

    for node in tree.body:
        if isinstance(node, ast.Import):
            kept = []
            unused = []

            for alias in node.names:
                bound = alias.asname or alias.name.split(".")[0]

                if bound in loaded:
                    kept.append(alias)
                else:
                    unused.append(alias)

            if unused:
                removals.append((node, unused, kept))

        elif isinstance(node, ast.ImportFrom):
            if node.module == "__future__":
                continue

            if any(alias.name == "*" for alias in node.names):
                continue

            kept = []
            unused = []

            for alias in node.names:
                bound = alias.asname or alias.name

                if bound in loaded:
                    kept.append(alias)
                else:
                    unused.append(alias)

            if unused:
                removals.append((node, unused, kept))

    return removals


def _collect_unused_local_vars(tree):
    """Find simple unused local assignments without changing the source."""
    unused_nodes = []

    for function in ast.walk(tree):
        if not isinstance(
            function, (ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            continue

        assigned = {}
        loaded = set()
        augmented = set()

        for node in ast.walk(function):
            if node is function:
                continue

            if isinstance(node, ast.Name):
                if isinstance(node.ctx, ast.Load):
                    loaded.add(node.id)

            elif isinstance(node, ast.AugAssign):
                if isinstance(node.target, ast.Name):
                    augmented.add(node.target.id)

        for statement in function.body:
            if (
                isinstance(statement, ast.Assign)
                and len(statement.targets) == 1
                and isinstance(statement.targets[0], ast.Name)
            ):
                name = statement.targets[0].id

                if not name.startswith("_"):
                    assigned.setdefault(name, []).append(statement)

        for name, statements in assigned.items():
            if (
                len(statements) == 1
                and name not in loaded
                and name not in augmented
            ):
                statement = statements[0]

                if _is_pure_literal_expr(statement.value):
                    unused_nodes.append((name, statement))

    return unused_nodes


def _target_names(target):
    """Return names assigned by a for-loop target."""
    names = set()

    for node in ast.walk(target):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names.add(node.id)

    return names


def _collect_loop_comprehensions(tree, source):
    """Find safe simple list-building loops."""
    matches = []

    for parent in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            statements = getattr(parent, field, None)

            if not isinstance(statements, list):
                continue

            for idx in range(len(statements) - 1):
                first = statements[idx]
                second = statements[idx + 1]

                if not (
                    isinstance(first, ast.Assign)
                    and len(first.targets) == 1
                    and isinstance(first.targets[0], ast.Name)
                    and isinstance(first.value, ast.List)
                    and not first.value.elts
                ):
                    continue

                list_name = first.targets[0].id

                if not (
                    isinstance(second, ast.For)
                    and not second.orelse
                    and len(second.body) == 1
                    and isinstance(second.body[0], ast.Expr)
                    and isinstance(second.body[0].value, ast.Call)
                ):
                    continue

                call = second.body[0].value

                if not (
                    isinstance(call.func, ast.Attribute)
                    and call.func.attr == "append"
                    and isinstance(call.func.value, ast.Name)
                    and call.func.value.id == list_name
                    and len(call.args) == 1
                    and not call.keywords
                    and not isinstance(call.args[0], ast.Starred)
                ):
                    continue

                expression = call.args[0]

                if (
                    list_name in _collect_loaded_names(second.iter)
                    or list_name in _collect_loaded_names(expression)
                ):
                    continue

                loop_names = _target_names(second.target)

                # A list comprehension does not leak its loop variables.
                # Do not transform if a loop variable is read afterwards.
                later_loaded = set()

                for later_statement in statements[idx + 2:]:
                    later_loaded.update(
                        _collect_loaded_names(later_statement)
                    )

                if loop_names & later_loaded:
                    continue

                # Be conservative when the target is used by a nested scope.
                if any(
                    isinstance(node, (ast.Lambda, ast.FunctionDef, ast.AsyncFunctionDef))
                    for node in ast.walk(expression)
                ):
                    continue

                target_src = ast.get_source_segment(source, second.target)
                iter_src = ast.get_source_segment(source, second.iter)
                expr_src = ast.get_source_segment(source, expression)

                if target_src and iter_src and expr_src:
                    replacement = (
                        f"{list_name} = "
                        f"[{expr_src} for {target_src} in {iter_src}]"
                    )
                    matches.append((first, second, list_name, replacement))

    return matches


def _find_division_by_zero(tree):
    """Find division, floor division, or modulo by a constant zero."""
    findings = []

    for node in ast.walk(tree):
        if not isinstance(node, ast.BinOp):
            continue

        if not isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)):
            continue

        divisor = node.right
        is_zero = (
            isinstance(divisor, ast.Constant)
            and not isinstance(divisor.value, bool)
            and divisor.value == 0
        )

        if (
            isinstance(divisor, ast.UnaryOp)
            and isinstance(divisor.op, (ast.UAdd, ast.USub))
            and isinstance(divisor.operand, ast.Constant)
        ):
            is_zero = (
                not isinstance(divisor.operand.value, bool)
                and divisor.operand.value == 0
            )

        if is_zero:
            findings.append(node)

    return findings


def fix_code(code: str) -> dict:
    """
    Analyze Python code statically and return a corrected version.

    The submitted code is never executed.
    """
    if not isinstance(code, str) or not code.strip():
        return {
            "fixed_code": code or "",
            "changed": False,
            "changes": [],
            "notes": [],
        }

    original = code
    working = code.replace("\r\n", "\n").replace("\r", "\n")
    changes = []
    notes = []

    try:
        tree = ast.parse(working)

    except SyntaxError:
        repaired, colon_changes = _try_fix_missing_colons(working)

        if colon_changes:
            working = repaired
            changes.extend(colon_changes)

        try:
            tree = ast.parse(working)

        except SyntaxError as err:
            cleaned_lines = [
                line.rstrip() for line in working.splitlines()
            ]
            cleaned = "\n".join(cleaned_lines) + "\n"

            if cleaned != working:
                changes.append({
                    "rule": "whitespace",
                    "line": 1,
                    "summary_en": (
                        "Cleaned trailing whitespace and ensured a final newline."
                    ),
                    "summary_ar": (
                        "تم تنظيف المسافات الزائدة وإضافة سطر ختامي."
                    ),
                })
                working = cleaned

            notes.append({
                "en": (
                    f"Syntax error at line {err.lineno or 1}: {err.msg}. "
                    "Fix it manually so full auto-fixes can run."
                ),
                "ar": (
                    f"يوجد خطأ صياغة في السطر {err.lineno or 1}: {err.msg}. "
                    "يرجى إصلاحه يدويًا لإكمال التصحيح التلقائي."
                ),
            })

            return {
                "fixed_code": working,
                "changed": working != original,
                "changes": changes,
                "notes": notes,
            }

    for node in _find_division_by_zero(tree):
        notes.append({
            "en": (
                f"Line {node.lineno}: division by zero detected. "
                "The correct divisor is unknown, so manual review is required."
            ),
            "ar": (
                f"السطر {node.lineno}: تم اكتشاف قسمة على صفر. "
                "لا يمكن تحديد المقسوم عليه الصحيح تلقائيًا؛ "
                "يرجى مراجعة السطر يدويًا."
            ),
        })

    offsets = _line_offset_table(working)
    edits = []

    def add_edit(start, end, replacement):
        for old_start, old_end, _ in edits:
            if not (end <= old_start or start >= old_end):
                return False

            if start == end == old_start == old_end:
                return False

        edits.append((start, end, replacement))
        return True

    # 1. Review subprocess shell usage conservatively.
    sub_modules, sub_functions = _subprocess_aliases(tree)

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue

        is_subprocess_call = (
            isinstance(node.func, ast.Attribute)
            and node.func.attr in _SUBPROCESS_FUNCS
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id in sub_modules
        ) or (
            isinstance(node.func, ast.Name)
            and node.func.id in sub_functions
        )

        if not is_subprocess_call:
            continue

        shell_keyword = next(
            (
                keyword
                for keyword in node.keywords
                if keyword.arg == "shell"
                and isinstance(keyword.value, ast.Constant)
                and keyword.value.value is True
            ),
            None,
        )

        if shell_keyword is None:
            continue

        command_args = (
            _safe_subprocess_arg_list(node.args[0], working)
            if node.args else None
        )

        function_source = ast.get_source_segment(working, node.func)

        if not command_args or not function_source:
            notes.append({
                "en": (
                    f"Line {node.lineno}: shell=True could not be safely "
                    "auto-converted. Review the command manually."
                ),
                "ar": (
                    f"السطر {node.lineno}: تعذر تحويل shell=True تلقائيًا "
                    "بشكل آمن. يرجى مراجعة الأمر يدويًا."
                ),
            })
            continue

        new_args = ["[" + ", ".join(command_args) + "]"]

        for extra_arg in node.args[1:]:
            segment = ast.get_source_segment(working, extra_arg)

            if segment:
                new_args.append(segment)

        kept_keywords = [
            ast.get_source_segment(working, keyword)
            for keyword in node.keywords
            if keyword is not shell_keyword
            and ast.get_source_segment(working, keyword)
        ]

        start, end = _span(working, offsets, node)

        replacement = (
            f"{function_source}("
            f"{', '.join(new_args + kept_keywords)})"
        )

        if add_edit(start, end, replacement):
            changes.append({
                "rule": "shell_true",
                "line": node.lineno,
                "summary_en": (
                    f"Replaced shell=True with an argument list "
                    f"in {function_source}() on line {node.lineno}."
                ),
                "summary_ar": (
                    f"تم استبدال shell=True بقائمة وسائط في "
                    f"{function_source}() بالسطر {node.lineno}."
                ),
            })

    # 2. Never replace eval automatically.
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "eval"
        ):
            notes.append({
                "en": (
                    f"Line {node.lineno}: eval() can execute dynamic code. "
                    "It was not replaced automatically because "
                    "ast.literal_eval() does not support all eval() expressions. "
                    "Review manually."
                ),
                "ar": (
                    f"السطر {node.lineno}: استخدام eval() قد ينفذ كودًا "
                    "ديناميكيًا. لم يتم استبداله تلقائيًا لأن "
                    "ast.literal_eval() لا تدعم كل التعبيرات. "
                    "يرجى المراجعة يدويًا."
                ),
            })

    # 3. Flag hardcoded secrets without changing program behavior.
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and _SECRET_NAME_RE.match(node.targets[0].id)
            and isinstance(node.value, ast.Constant)
            and isinstance(node.value.value, str)
            and node.value.value != ""
        ):
            notes.append({
                "en": (
                    f"Line {node.lineno}: '{node.targets[0].id}' may contain "
                    "a hardcoded secret. Move it to a securely configured "
                    "environment variable manually."
                ),
                "ar": (
                    f"السطر {node.lineno}: المتغير "
                    f"'{node.targets[0].id}' قد يحتوي على قيمة سرية مكتوبة "
                    "مباشرة. انقليها يدويًا إلى متغير بيئة مضبوط بشكل آمن."
                ),
            })

    # 4. Do not change bare except because it changes exception behavior.
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            notes.append({
                "en": (
                    f"Line {node.lineno}: bare except catches exceptions "
                    "such as KeyboardInterrupt and SystemExit. "
                    "Choose an appropriate exception type manually."
                ),
                "ar": (
                    f"السطر {node.lineno}: except العامة قد تلتقط استثناءات "
                    "مثل KeyboardInterrupt وSystemExit. "
                    "يرجى تحديد نوع الاستثناء المناسب يدويًا."
                ),
            })

    # 5. Mutable default arguments.
    for function in ast.walk(tree):
        if not isinstance(
            function, (ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            continue

        positional_args = (
            list(function.args.posonlyargs)
            + list(function.args.args)
        )

        defaults = function.args.defaults or []

        paired = list(
            zip(
                positional_args[len(positional_args) - len(defaults):],
                defaults,
            )
        )

        paired += list(
            zip(
                function.args.kwonlyargs or [],
                function.args.kw_defaults or [],
            )
        )

        if not function.body:
            continue

        first_statement = function.body[0]

        has_docstring = (
            isinstance(first_statement, ast.Expr)
            and isinstance(first_statement.value, ast.Constant)
            and isinstance(first_statement.value.value, str)
        )

        if has_docstring and len(function.body) > 1:
            anchor = function.body[1]
        elif has_docstring:
            anchor = None
        else:
            anchor = first_statement

        # Skip single-line functions (`def f(x=[]): return x`) where an
        # indented initialization block cannot be safely inserted.
        if anchor is not None and anchor.lineno <= function.lineno:
            continue

        if anchor is None and first_statement.end_lineno <= function.lineno:
            continue

        initializations = []

        for argument, default in paired:
            if default is None:
                continue

            if isinstance(default, ast.List) and not default.elts:
                initial_value = "[]"

            elif isinstance(default, ast.Dict) and not default.keys:
                initial_value = "{}"

            else:
                continue

            start, end = _span(working, offsets, default)

            if add_edit(start, end, "None"):
                initializations.append((argument.arg, initial_value))

        if initializations:
            indent = (
                _line_indent(working, anchor.lineno)
                if anchor is not None
                else _line_indent(working, first_statement.lineno)
            )

            snippet = "".join(
                f"{indent}if {name} is None:\n"
                f"{indent}    {name} = {value}\n"
                for name, value in initializations
            )

            if anchor is not None:
                insert_position = offsets[anchor.lineno - 1]
            else:
                insert_position = _abs_pos(
                    working,
                    offsets,
                    first_statement.end_lineno,
                    first_statement.end_col_offset,
                )
                snippet = "\n" + snippet.rstrip("\n")

            if add_edit(insert_position, insert_position, snippet):
                names = ", ".join(
                    name for name, _ in initializations
                )

                changes.append({
                    "rule": "mutable_default",
                    "line": function.lineno,
                    "summary_en": (
                        f"Replaced mutable default argument ({names}) "
                        f"with None in '{function.name}' "
                        f"on line {function.lineno}."
                    ),
                    "summary_ar": (
                        f"تم استبدال القيمة الافتراضية القابلة للتغيير "
                        f"({names}) بـ None داخل الدالة "
                        f"'{function.name}' في السطر {function.lineno}."
                    ),
                })

    # 6. Convert only conservative loop + append patterns.
    for first, second, list_name, comprehension in (
        _collect_loop_comprehensions(tree, working)
    ):
        start, _ = _span(working, offsets, first)
        _, end = _span(working, offsets, second)

        if add_edit(start, end, comprehension):
            changes.append({
                "rule": "loop_comprehension",
                "line": first.lineno,
                "summary_en": (
                    f"Converted loop appending to '{list_name}' "
                    f"into a list comprehension on line {first.lineno}."
                ),
                "summary_ar": (
                    f"تم تحويل حلقة الإضافة إلى '{list_name}' "
                    f"إلى List Comprehension في السطر {first.lineno}."
                ),
            })

    # 7. Imports are preserved to avoid removing modules with side effects.

    # 8. Fold safe constant numeric expressions.
    def visit_constants(node):
        if isinstance(node, ast.BinOp):
            try:
                value = _fold_const(node)
            except (ValueError, ArithmeticError, TypeError, OverflowError):
                value = None

            if value is not None:
                start, end = _span(working, offsets, node)

                if add_edit(start, end, repr(value)):
                    changes.append({
                        "rule": "constant_expression",
                        "line": node.lineno,
                        "summary_en": (
                            f"Simplified constant expression to "
                            f"{value} on line {node.lineno}."
                        ),
                        "summary_ar": (
                            f"تم تبسيط التعبير الثابت إلى "
                            f"{value} في السطر {node.lineno}."
                        ),
                    })

                return

        for child in ast.iter_child_nodes(node):
            visit_constants(child)

    visit_constants(tree)

    # Apply edits from bottom to top.
    result = working

    for start, end, replacement in sorted(
        edits,
        key=lambda item: (item[0], item[1]),
        reverse=True,
    ):
        result = (
            result[:start]
            + replacement
            + result[end:]
        )

    # Clean trailing whitespace and normalize blank lines.
    cleaned_lines = [
        line.rstrip() for line in result.splitlines()
    ]

    while cleaned_lines and cleaned_lines[0] == "":
        cleaned_lines.pop(0)

    normalized_lines = []
    blank_run = 0

    for line in cleaned_lines:
        if line == "":
            blank_run += 1

            if blank_run <= 2:
                normalized_lines.append(line)
        else:
            blank_run = 0
            normalized_lines.append(line)

    final_code = (
        "\n".join(normalized_lines) + "\n"
        if normalized_lines else ""
    )

    if final_code != working and not edits:
        changes.append({
            "rule": "whitespace",
            "line": 1,
            "summary_en": (
                "Cleaned trailing whitespace and normalized newlines."
            ),
            "summary_ar": (
                "تم تنظيف المسافات الزائدة وتنسيق الأسطر الفارغة."
            ),
        })

    # Never return invalid Python syntax.
    try:
        ast.parse(final_code)

    except SyntaxError:
        final_code = working
        changes = []

        notes.append({
            "en": (
                "Could not safely apply all automatic fixes without "
                "altering syntax; kept the original code."
            ),
            "ar": (
                "تعذر تطبيق التصحيح التلقائي بالكامل دون التأثير "
                "على الصياغة؛ تم الإبقاء على الكود الأصلي."
            ),
        })

    if not changes and not notes:
        notes.append({
            "en": (
                "No automatic fixes were needed; the code is already "
                "clean within the fixer's rules."
            ),
            "ar": (
                "لا توجد تعديلات تلقائية مطلوبة؛ الكود سليم "
                "ضمن قواعد التصحيح التلقائي."
            ),
        })

    return {
        "fixed_code": final_code,
        "changed": final_code != original.replace("\r\n", "\n").replace("\r", "\n"),
        "changes": sorted(
            changes,
            key=lambda change: change.get("line", 0),
        ),
        "notes": notes,
    }
