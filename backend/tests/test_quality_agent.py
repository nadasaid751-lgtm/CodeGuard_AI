
"""Automated tests for CodeGuard AI Code Quality Agent."""

import os
import unittest
from unittest.mock import patch

from agents.quality_agent import analyze_quality, _calculate_score


class TestQualityAgent(unittest.TestCase):

    def test_valid_code_result_schema(self):
        code = (
            '"""Module docs."""\n\n'
            'def add(first, second):\n'
            '    """Add two numbers."""\n'
            '    return first + second\n'
        )
        result = analyze_quality(code)

        self.assertEqual(result["agent"], "Code Quality Agent")
        self.assertIn("score", result)
        self.assertTrue(0 <= result["score"] <= 10)
        self.assertIsInstance(result["issues"], list)

        for issue in result["issues"]:
            for key in (
                "issue", "line", "severity",
                "description", "suggestion"
            ):
                self.assertIn(key, issue)

    def test_empty_input(self):
        self.assertIn("error", analyze_quality(""))

    def test_non_string_input(self):
        self.assertIn("error", analyze_quality(None))

    def test_syntax_error(self):
        result = analyze_quality("def broken(\n    print('x')")
        self.assertIn("Syntax Error", result["error"])

    def test_quality_issues_are_detected(self):
        code = (
            "def x(items=[]):\n"
            "    try:\n"
            "        unused = 1\n"
            "    except:\n"
            "        pass\n"
            "    return 2\n"
            "    print('never')\n"
        )
        result = analyze_quality(code)
        symbols = {item["issue"] for item in result["issues"]}

        expected = {
            "invalid-name",
            "mutable-default-argument",
            "bare-except",
            "unreachable",
        }
        self.assertTrue(
            expected.issubset(symbols),
            f"Missing issues: {expected - symbols}"
        )

    def test_user_code_is_not_executed(self):
        marker = os.path.join(
            os.getcwd(), "codeguard_execution_marker.tmp"
        )

        if os.path.exists(marker):
            os.remove(marker)

        code = (
            "from pathlib import Path\n"
            f"Path({marker!r}).write_text('executed')\n"
        )

        analyze_quality(code)
        self.assertFalse(os.path.exists(marker))

    def test_temporary_file_cleanup(self):
        import agents.quality_agent as module

        original_remove = module.os.remove
        removed_paths = []

        def tracked_remove(path):
            removed_paths.append(path)
            return original_remove(path)

        with patch.object(
            module.os, "remove", side_effect=tracked_remove
        ):
            analyze_quality("value = 1\n")

        self.assertTrue(removed_paths)
        self.assertFalse(os.path.exists(removed_paths[-1]))

    def test_high_complexity_is_detected(self):
        code = """
def complicated(a, b, c, d):
    if a:
        if b:
            if c:
                if d:
                    pass
    for x in range(3):
        while x:
            if a:
                if b:
                    if c:
                        if d:
                            if a:
                                pass
"""
        result = analyze_quality(code)
        symbols = {item["issue"] for item in result["issues"]}
        self.assertIn("high-complexity", symbols)

    def test_class_naming_is_checked(self):
        result = analyze_quality(
            "class badClass:\n"
            "    pass\n"
        )
        symbols = {item["issue"] for item in result["issues"]}
        self.assertIn("invalid-name", symbols)

    def test_unreachable_after_return_is_detected(self):
        result = analyze_quality(
            "def example():\n"
            "    return 1\n"
            "    print('unreachable')\n"
        )
        symbols = {item["issue"] for item in result["issues"]}
        self.assertIn("unreachable", symbols)

    def test_conditional_branches_do_not_create_false_unreachable(self):
        code = (
            "def example(condition):\n"
            "    if condition:\n"
            "        return 1\n"
            "    print('still reachable')\n"
        )
        result = analyze_quality(code)

        false_positives = [
            item for item in result["issues"]
            if item["issue"] == "unreachable"
            and item["line"] == 4
        ]
        self.assertEqual(false_positives, [])

    def test_score_uses_pylint_score(self):
        issues = []
        low_pylint = _calculate_score(2.0, [], issues)
        high_pylint = _calculate_score(9.0, [], issues)

        self.assertNotEqual(low_pylint, high_pylint)


if __name__ == "__main__":
    unittest.main()
