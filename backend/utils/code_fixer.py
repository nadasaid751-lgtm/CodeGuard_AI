"""
Static Python Code Fixer - CodeGuard AI

Applies safe, deterministic fixes to Python source code using AST analysis
without ever executing the submitted code.
"""

import ast
import operator
import re
import shlex

_SECRET_NAME_RE = re.compile(
    r"^(?:password|passwd|pwd|secret|api_key|apikey|access_token|auth_token|token)$",
    re.IGNORECASE,
)

_SUBPROCESS_FUNCS = {"call", "run", "Popen", "check_call", "check_output"}
_SHELL_META_RE = re.compile(r"[|;&><`$*?~\n]")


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
            (k is None or _is_pure_literal_expr(k)) and _is_pure_literal_expr(v)
            for k, v in zip(node.keys, node.values)
        )
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub, ast.Not)):
        return _is_pure_literal_expr(node.operand)
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        return _is_pure_literal_expr(node.left) and _is_pure_literal_expr(node.right)
    return False


def _fold_const(node):
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError("not numeric")
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        val = _fold_const(node.operand)
        return -val if isinstance(node.op, ast.USub) else val
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        left, right = _fold_const(node.left), _fold_const(node.right)
        if isinstance(node.op, ast.Pow) and (abs(right) > 100 or abs(left) > 10**6):
            raise ValueError("too large")
        try:
            return _BIN_OPS[type(node.op)](left, right)
        except ArithmeticError as exc:
            raise ValueError(str(exc)) from exc
    raise ValueError("not foldable")


def _try_fix_missing_colons(code):
    """Try inserting a missing ':' on block header lines when SyntaxError occurs."""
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
            nl = lines[idx][len(line_no_nl):]
            m = _COLON_HEADER_RE.match(line_no_nl)
            if not m:
                break
            head, comment = m.group(1).rstrip(), m.group(2)
            if head.endswith(":"):
                break
            lines[idx] = f"{head}:{comment}{nl}"
            changes.append({
                "rule": "missing_colon",
                "line": err.lineno or (idx + 1),
                "summary_en": f"Added missing ':' on line {err.lineno or (idx + 1)}.",
                "summary_ar": f"تمت إضافة النقطتين (:) المفقودتين في السطر {err.lineno or (idx + 1)}.",
            })
    return "".join(lines), changes


def _has_import(tree, module_name):
    for node in tree.body:
        if isinstance(node, ast.Import):
            if any(a.name == module_name and (a.asname is None or a.asname == module_name) for a in node.names):
                return True
    return False


def _subprocess_aliases(tree):
    """Return module aliases and direct function aliases imported from subprocess."""
    mod_names = set()
    func_names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "subprocess":
                    mod_names.add(alias.asname or "subprocess")
        elif isinstance(node, ast.ImportFrom) and node.module == "subprocess":
            for alias in node.names:
                if alias.name in _SUBPROCESS_FUNCS:
                    func_names.add(alias.asname or alias.name)
    return mod_names, func_names


def _flatten_add_parts(node):
    """Flatten string/expression `a + b + c` trees into a list of AST nodes."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _flatten_add_parts(node.left)
        right = _flatten_add_parts(node.right)
        if left is not None and right is not None:
            return left + right
        return None
    return [node]


def _safe_subprocess_arg_list(cmd_node, source):
    """
    Convert a simple command expression into a list of Python argument source strings.
    Returns None if the command cannot be safely decomposed without changing behavior.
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
            # If adjacent to a dynamic expression, require whitespace on the boundary
            if idx > 0 and not isinstance(parts[idx - 1], ast.Constant):
                if not text[:1].isspace():
                    return None
            if idx < len(parts) - 1 and not isinstance(parts[idx + 1], ast.Constant):
                if not text[-1:].isspace():
                    return None
            try:
                tokens = shlex.split(text)
            except ValueError:
                return None
            args_out.extend(repr(tok) for tok in tokens)
        elif isinstance(part, (ast.Name, ast.Attribute, ast.Subscript)):
            # Adjacent non-constant parts (e.g. a + b) have no guaranteed space separator
            if idx > 0 and not isinstance(parts[idx - 1], ast.Constant):
                return None
            seg = ast.get_source_segment(source, part)
            if not seg:
                return None
            args_out.append(seg)
        else:
            return None

    return args_out if args_out else None


def _line_offset_table(text):
    """Return list of character offsets where each 1-based line begins."""
    offsets = [0]
    for i, ch in enumerate(text):
        if ch == "\n":
            offsets.append(i + 1)
    return offsets


def _abs_pos(offsets, lineno, col_offset):
    return offsets[lineno - 1] + col_offset


def _span(offsets, node):
    return (
        _abs_pos(offsets, node.lineno, node.col_offset),
        _abs_pos(offsets, node.end_lineno, node.end_col_offset),
    )


def _line_indent(text, lineno):
    lines = text.splitlines()
    if 1 <= lineno <= len(lines):
        line = lines[lineno - 1]
        return line[: len(line) - len(line.lstrip(" \t"))]
    return ""


def _collect_loaded_names(root):
    loaded = set()
    for node in ast.walk(root):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            loaded.add(node.id)
    return loaded


def _collect_unused_imports(tree):
    """Return line-based edits or full-statement removals for unused imports."""
    loaded = _collect_loaded_names(tree)
    removals = []  # (stmt_node, unused_aliases, kept_aliases)
    for node in tree.body:
        if isinstance(node, ast.Import):
            kept, unused = [], []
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
            if any(a.name == "*" for a in node.names):
                continue
            kept, unused = [], []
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
    """Find unused local variable assignments inside functions that are safe to remove."""
    unused_nodes = []
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        assigned = {}
        loaded = set()
        aug_assigned = set()
        for node in ast.walk(fn):
            if node is fn:
                continue
            if isinstance(node, ast.Name):
                if isinstance(node.ctx, ast.Load):
                    loaded.add(node.id)
            elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name):
                aug_assigned.add(node.target.id)
        for stmt in fn.body:
            if (
                isinstance(stmt, ast.Assign)
                and len(stmt.targets) == 1
                and isinstance(stmt.targets[0], ast.Name)
            ):
                name = stmt.targets[0].id
                if not name.startswith("_"):
                    assigned.setdefault(name, []).append(stmt)
        for name, stmts in assigned.items():
            if len(stmts) == 1 and name not in loaded and name not in aug_assigned:
                stmt = stmts[0]
                if _is_pure_literal_expr(stmt.value):
                    unused_nodes.append((name, stmt))
    return unused_nodes


def _collect_loop_comprehensions(tree, source):
    """Find simple `x = []` + `for ...: x.append(expr)` pairs."""
    matches = []
    for parent in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            stmts = getattr(parent, field, None)
            if not isinstance(stmts, list):
                continue
            for idx in range(len(stmts) - 1):
                first, second = stmts[idx], stmts[idx + 1]
                if not (
                    isinstance(first, ast.Assign)
                    and len(first.targets) == 1
                    and isinstance(first.targets[0], ast.Name)
                    and isinstance(first.value, ast.List)
                    and len(first.value.elts) == 0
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
                expr_node = call.args[0]
                if list_name in _collect_loaded_names(second.iter) or list_name in _collect_loaded_names(expr_node):
                    continue
                target_src = ast.get_source_segment(source, second.target)
                iter_src = ast.get_source_segment(source, second.iter)
                expr_src = ast.get_source_segment(source, expr_node)
                if target_src and iter_src and expr_src:
                    matches.append((first, second, list_name, f"{list_name} = [{expr_src} for {target_src} in {iter_src}]"))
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
    Analyze Python code statically and return a corrected version with change summaries.
    Never executes the submitted code.
    """
    if not isinstance(code, str) or not code.strip():
        return {"fixed_code": code or "", "changed": False, "changes": [], "notes": []}

    original = code
    working = code.replace("\r\n", "\n").replace("\r", "\n")
    changes = []
    notes = []

    try:
        tree = ast.parse(working)
    except SyntaxError as err:
        repaired, colon_changes = _try_fix_missing_colons(working)
        if colon_changes:
            working = repaired
            changes.extend(colon_changes)
        try:
            tree = ast.parse(working)
        except SyntaxError as err2:
            cleaned_lines = [ln.rstrip() for ln in working.splitlines()]
            cleaned = "\n".join(cleaned_lines) + "\n"
            if cleaned != working:
                changes.append({
                    "rule": "whitespace",
                    "line": 1,
                    "summary_en": "Cleaned trailing whitespace and ensured a final newline.",
                    "summary_ar": "تم تنظيف المسافات الزائدة في نهاية الأسطر وإضافة سطر ختامي.",
                })
                working = cleaned
            notes.append({
                "en": f"Syntax error at line {err2.lineno or 1}: {err2.msg}. Fix it manually so full auto-fixes can run.",
                "ar": f"يوجد خطأ صياغة في السطر {err2.lineno or 1}: {err2.msg}. يرجى إصلاحه يدويًا لإكمال التصحيح التلقائي.",
            })
            return {
                "fixed_code": working,
                "changed": working != original,
                "changes": changes,
                "notes": notes,
            }

    # Detect division by zero without guessing an unsafe correction.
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
    edits = []  # (start, end, replacement)
    need_import_ast = False
    need_import_os = False

    def add_edit(start, end, repl):
        # Avoid overlapping spans
        for s, e, _ in edits:
            if not (end <= s or start >= e):
                return False
        edits.append((start, end, repl))
        return True

    # 1. Security: subprocess(..., shell=True) -> safe argument list (only when safely convertible)
    sub_mods, sub_funcs = _subprocess_aliases(tree)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        is_sub_call = (
            isinstance(node.func, ast.Attribute)
            and node.func.attr in _SUBPROCESS_FUNCS
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id in sub_mods
        ) or (
            isinstance(node.func, ast.Name) and node.func.id in sub_funcs
        )
        if not is_sub_call:
            continue
        shell_kw = next(
            (kw for kw in node.keywords if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True),
            None,
        )
        if not shell_kw:
            continue
        cmd_list = _safe_subprocess_arg_list(node.args[0], working) if node.args else None
        func_src = ast.get_source_segment(working, node.func)
        if not cmd_list or not func_src:
            notes.append({
                "en": (
                    f"Line {node.lineno}: shell=True could not be safely auto-converted to an "
                    "argument list. Review manually and pass a list of arguments without shell=True."
                ),
                "ar": (
                    f"السطر {node.lineno}: تعذر تحويل shell=True تلقائيًا بأمان إلى قائمة وسائط. "
                    "يرجى المراجعة اليدوية وتمرير الأمر كقائمة (list) بدون shell=True."
                ),
            })
            continue
        new_args = ["[" + ", ".join(cmd_list) + "]"]
        for extra_arg in node.args[1:]:
            seg = ast.get_source_segment(working, extra_arg)
            if seg:
                new_args.append(seg)
        kept_kws = [
            ast.get_source_segment(working, kw)
            for kw in node.keywords
            if kw is not shell_kw and ast.get_source_segment(working, kw)
        ]
        s, e = _span(offsets, node)
        if add_edit(s, e, f"{func_src}({', '.join(new_args + kept_kws)})"):
            changes.append({
                "rule": "shell_true",
                "line": node.lineno,
                "summary_en": f"Replaced shell=True with a safe argument list in {func_src}() on line {node.lineno}.",
                "summary_ar": f"تم استبدال shell=True بقائمة وسائط آمنة في {func_src}() بالسطر {node.lineno}.",
            })

    # 2. Security: eval(x) -> ast.literal_eval(x)
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "eval"
            and len(node.args) == 1
            and not node.keywords
        ):
            s, e = _span(offsets, node.func)
            if add_edit(s, e, "ast.literal_eval"):
                need_import_ast = True
                changes.append({
                    "rule": "eval_to_literal_eval",
                    "line": node.lineno,
                    "summary_en": f"Replaced eval() with safe ast.literal_eval() on line {node.lineno}.",
                    "summary_ar": f"تم استبدال eval() بالدالة الآمنة ast.literal_eval() في السطر {node.lineno}.",
                })

    # 3. Security: hardcoded secrets -> os.environ.get(...)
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
            env_key = node.targets[0].id.upper()
            s, e = _span(offsets, node.value)
            if add_edit(s, e, f'os.environ.get("{env_key}", "")'):
                need_import_os = True
                changes.append({
                    "rule": "hardcoded_secret",
                    "line": node.lineno,
                    "summary_en": f"Replaced hardcoded secret '{node.targets[0].id}' with os.environ.get(\"{env_key}\", \"\") on line {node.lineno}.",
                    "summary_ar": f"تم استبدال القيمة السرية المكتوبة مباشرة '{node.targets[0].id}' بقراءتها من متغير البيئة {env_key} في السطر {node.lineno}.",
                })

    # 4. Bug/Quality: bare except -> except Exception:
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            line_start = offsets[node.lineno - 1]
            line_text = working[line_start:offsets[node.lineno] if node.lineno < len(offsets) else len(working)]
            m = re.match(r"^(\s*except)(\s*:)", line_text)
            if m:
                s = line_start + len(m.group(1))
                e = s + len(m.group(2))
                if add_edit(s, e, " Exception:"):
                    changes.append({
                        "rule": "bare_except",
                        "line": node.lineno,
                        "summary_en": f"Changed bare 'except:' to 'except Exception:' on line {node.lineno}.",
                        "summary_ar": f"تم تعديل 'except:' العامة إلى 'except Exception:' في السطر {node.lineno}.",
                    })

    # 5. Bug/Quality: mutable default arguments -> None + inside-body init
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        pos_args = list(fn.args.posonlyargs) + list(fn.args.args)
        defaults = fn.args.defaults or []
        paired = list(zip(pos_args[len(pos_args) - len(defaults):], defaults))
        paired += list(zip(fn.args.kwonlyargs or [], fn.args.kw_defaults or []))
        inits = []
        for arg_node, def_node in paired:
            if def_node is None:
                continue
            if isinstance(def_node, ast.List) and len(def_node.elts) == 0:
                init_val = "[]"
            elif isinstance(def_node, ast.Dict) and len(def_node.keys) == 0:
                init_val = "{}"
            else:
                continue
            s, e = _span(offsets, def_node)
            if add_edit(s, e, "None"):
                inits.append((arg_node.arg, init_val))
        if inits and fn.body:
            first_stmt = fn.body[0]
            has_doc = (
                isinstance(first_stmt, ast.Expr)
                and isinstance(first_stmt.value, ast.Constant)
                and isinstance(first_stmt.value.value, str)
            )
            anchor = fn.body[1] if (has_doc and len(fn.body) > 1) else first_stmt
            indent = _line_indent(working, anchor.lineno)
            snippet = "".join(f"{indent}if {name} is None:\n{indent}    {name} = {val}\n" for name, val in inits)
            if has_doc and len(fn.body) == 1:
                insert_pos = _abs_pos(offsets, first_stmt.end_lineno, first_stmt.end_col_offset)
                snippet = "\n" + snippet.rstrip("\n")
            else:
                insert_pos = offsets[anchor.lineno - 1]
            if add_edit(insert_pos, insert_pos, snippet):
                names_str = ", ".join(n for n, _ in inits)
                changes.append({
                    "rule": "mutable_default",
                    "line": fn.lineno,
                    "summary_en": f"Replaced mutable default argument ({names_str}) with None in '{fn.name}' on line {fn.lineno}.",
                    "summary_ar": f"تم استبدال القيمة الافتراضية القابلة للتغيير ({names_str}) بـ None داخل الدالة '{fn.name}' في السطر {fn.lineno}.",
                })

    # 6. Optimization: loop + append -> list comprehension
    for first, second, list_name, comp_src in _collect_loop_comprehensions(tree, working):
        s, _ = _span(offsets, first)
        _, e = _span(offsets, second)
        if add_edit(s, e, comp_src):
            changes.append({
                "rule": "loop_comprehension",
                "line": first.lineno,
                "summary_en": f"Converted loop appending to '{list_name}' into a list comprehension on line {first.lineno}.",
                "summary_ar": f"تم تحويل حلقة الإضافة إلى '{list_name}' إلى List Comprehension في السطر {first.lineno}.",
            })

    # 8. Imports are preserved to avoid removing modules with side effects.

    # 9. Optimization: constant numeric expressions (only top-level BinOp nodes not inside already edited spans)
    def visit_const(node):
        if isinstance(node, ast.BinOp):
            try:
                val = _fold_const(node)
            except ValueError:
                val = None
            if val is not None:
                s, e = _span(offsets, node)
                if add_edit(s, e, repr(val)):
                    changes.append({
                        "rule": "constant_expression",
                        "line": node.lineno,
                        "summary_en": f"Simplified constant expression to {val} on line {node.lineno}.",
                        "summary_ar": f"تم تبسيط التعبير الثابت إلى {val} في السطر {node.lineno}.",
                    })
                return
        for child in ast.iter_child_nodes(node):
            visit_const(child)

    visit_const(tree)

    # Apply edits from bottom to top
    result = working
    for s, e, repl in sorted(edits, key=lambda x: (x[0], x[1]), reverse=True):
        result = result[:s] + repl + result[e:]

    # Add missing imports required by security fixes
    extra_imports = []
    if need_import_ast and not _has_import(tree, "ast"):
        extra_imports.append("import ast")
    if need_import_os and not _has_import(tree, "os"):
        extra_imports.append("import os")
    if extra_imports:
        import_block = "\n".join(extra_imports) + "\n"
        # Place after module docstring if present
        insert_idx = 0
        if (
            tree.body
            and isinstance(tree.body[0], ast.Expr)
            and isinstance(tree.body[0].value, ast.Constant)
            and isinstance(tree.body[0].value.value, str)
        ):
            doc_end_line = tree.body[0].end_lineno
            lines_res = result.splitlines(keepends=True)
            insert_idx = sum(len(ln) for ln in lines_res[:doc_end_line])
            import_block = "\n" + import_block
        result = result[:insert_idx] + import_block + result[insert_idx:]

    # 10. Clean trailing whitespace, collapse excessive blank lines, ensure final newline
    cleaned_lines = [ln.rstrip() for ln in result.splitlines()]
    # Collapse leading blank lines left after removing top imports
    while cleaned_lines and cleaned_lines[0] == "":
        cleaned_lines.pop(0)
    normalized_lines = []
    blank_run = 0
    for ln in cleaned_lines:
        if ln == "":
            blank_run += 1
            if blank_run <= 2:
                normalized_lines.append(ln)
        else:
            blank_run = 0
            normalized_lines.append(ln)
    final_code = ("\n".join(normalized_lines) + "\n") if normalized_lines else ""

    if final_code != working and not edits and not extra_imports:
        changes.append({
            "rule": "whitespace",
            "line": 1,
            "summary_en": "Cleaned trailing whitespace and normalized newlines.",
            "summary_ar": "تم تنظيف المسافات الزائدة وتنسيق الأسطر الفارغة.",
        })

    # Safety check: never return invalid Python syntax when the original code parsed cleanly
    try:
        ast.parse(final_code)
    except SyntaxError:
        final_code = working
        changes = []
        notes.append({
            "en": "Could not safely auto-fix all issues without altering syntax; kept original code.",
            "ar": "تعذر تطبيق التصحيح التلقائي بالكامل دون التأثير على الصياغة؛ تم الإبقاء على الكود الأصلي.",
        })

    if not changes and not notes:
        notes.append({
            "en": "No automatic fixes were needed; the code is already clean within the fixer's rules.",
            "ar": "لا توجد تعديلات تلقائية مطلوبة؛ الكود سليم ضمن قواعد التصحيح التلقائي.",
        })

    return {
        "fixed_code": final_code,
        "changed": final_code != original.replace("\r\n", "\n"),
        "changes": sorted(changes, key=lambda c: c.get("line", 0)),
        "notes": notes,
    }
