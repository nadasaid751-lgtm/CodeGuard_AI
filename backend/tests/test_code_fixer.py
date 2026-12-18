"""Unit tests for static Python code fixer."""

import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from utils.code_fixer import fix_code  # noqa: E402


def test_fix_sample_code():
    sample = (
        "import subprocess\n\n"
        "def run_backup(path):\n"
        "    unused = 50\n"
        '    subprocess.call("tar czf backup.tgz " + path, shell=True)\n'
        "    return True\n"
    )
    res = fix_code(sample)
    assert res["changed"] is True
    assert "unused = 50" in res["fixed_code"]
    assert "shell=True" not in res["fixed_code"]
    assert "['tar', 'czf', 'backup.tgz', path]" in res["fixed_code"]
    ast.parse(res["fixed_code"])


def test_fix_subprocess_concat_preserves_formatting_and_indentation():
    code = (
        "import subprocess\n\n"
        "def run_command(user_input):\n"
        '    subprocess.call("echo " + user_input, shell=True)\n'
    )
    res = fix_code(code)
    assert res["changed"] is True
    assert res["fixed_code"] == (
        "import subprocess\n\n"
        "def run_command(user_input):\n"
        "    subprocess.call(['echo', user_input])\n"
    )
    assert any(c["rule"] == "shell_true" for c in res["changes"])
    ast.parse(res["fixed_code"])


def test_subprocess_unsafe_patterns_stay_unchanged_with_manual_review_note():
    cases = [
        "import subprocess\n\ndef run(cmd):\n    subprocess.run(cmd, shell=True)\n",
        'import subprocess\n\ndef run():\n    subprocess.call("ls | grep py", shell=True)\n',
        'import subprocess\n\ndef run(name):\n    subprocess.call("ls /tmp/" + name, shell=True)\n',
    ]
    for code in cases:
        res = fix_code(code)
        assert res["changed"] is False
        assert res["fixed_code"] == code
        assert "shell=True" in res["fixed_code"]
        assert any("manual" in n["en"].lower() for n in res["notes"])

def test_eval_secret_and_bare_except_flag_manual_review_without_unsafe_rewrites():
    code = (
        'password = "secret123"\n'
        "try:\n"
        "    val = eval(user_input)\n"
        "except:\n"
        "    val = None\n"
    )
    res = fix_code(code)
    assert res["changed"] is False
    assert res["fixed_code"] == code
    assert "ast.literal_eval" not in res["fixed_code"]
    assert "os.environ" not in res["fixed_code"]
    assert "except Exception:" not in res["fixed_code"]
    notes_en = " ".join(n["en"] for n in res["notes"]).lower()
    assert "eval()" in notes_en
    assert "hardcoded secret" in notes_en
    assert "bare except" in notes_en
    ast.parse(res["fixed_code"])


def test_fix_mutable_default_and_loop_append_preserves_unused_import():
    code = (
        "import json\n"
        "def collect(items=[]):\n"
        "    out = []\n"
        "    for x in items:\n"
        "        out.append(x * 2)\n"
        "    return out\n"
    )
    res = fix_code(code)
    assert res["changed"] is True
    assert "import json" in res["fixed_code"]
    assert "def collect(items=None):" in res["fixed_code"]
    assert "if items is None:\n        items = []" in res["fixed_code"]
    assert "out = [x * 2 for x in items]" in res["fixed_code"]
    ast.parse(res["fixed_code"])


def test_fix_mutable_default_skips_one_liner_safely():
    code = "def f(items=[]): return items\n"
    res = fix_code(code)
    assert res["changed"] is False
    assert res["fixed_code"] == code
    ast.parse(res["fixed_code"])


def test_fix_missing_colon():
    code = "def greet(name)\n    return name\n"
    res = fix_code(code)
    assert res["changed"] is True
    assert "def greet(name):" in res["fixed_code"]
    ast.parse(res["fixed_code"])


def test_clean_code_stays_valid():
    code = '"""Doc."""\n\ndef add(a, b):\n    """Sum."""\n    return a + b\n'
    res = fix_code(code)
    assert res["changed"] is False
    assert res["fixed_code"] == code
