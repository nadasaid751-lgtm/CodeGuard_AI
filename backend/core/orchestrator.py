"""
Orchestrator Agent - CodeGuard AI (Task 5)

Sends the same code to the four agents, collects their results in one
dictionary and adds a summary. It does not analyze the code itself.

Public API (used by the UI):
    run_analysis(code: str) -> dict

Returned shape (every key is always present):
    {
        "status":  "success" | "partial" | "failed" | "empty",
        "message": str,
        "bugs":         list  (or {"error": str} if the agent failed),
        "security":     list  (or {"error": str}),
        "quality":      dict with an "issues" list  (or {"error": str}),
        "optimization": list  (or {"error": str}),
        "summary": {
            "bugs_count": int | None,          # None = agent failed, NOT "clean"
            "security_count": int | None,
            "quality_count": int | None,
            "optimization_count": int | None,
            "total_count": int,                # successful agents only
            "failed_agents": list[str],
            "warnings": list[str],             # internal errors reported by agents
        },
    }
"""

import importlib
import logging

logger = logging.getLogger(__name__)

# result key -> (module, function). The names are agreed with the team.
_AGENT_SPECS = {
    "bugs": ("agents.bug_agent", "analyze_bugs"),
    "security": ("agents.security_agent", "analyze_security"),
    "quality": ("agents.quality_agent", "analyze_quality"),
    "optimization": ("agents.optimization_agent", "analyze_optimization"),
}

REQUIRED_KEYS = {"agent", "issue", "line", "severity", "description", "suggestion"}
# Quality notes have no "agent" key: it sits once on the outer dict (Task 3).
QUALITY_ITEM_KEYS = REQUIRED_KEYS - {"agent"}

# Items with these names mean "the agent itself had a problem", not "the user's
# code has a problem", so they are not counted.
_INTERNAL_ISSUES = {
    "Analysis Error", "Analysis Timeout", "Output Parsing Error", "Pylint Error",
    "Scanner Error", "Scanner Not Found", "Invalid Scanner Output", "Unexpected Error",
}


def _load_agents():
    """Import each agent separately so one broken file does not stop the others."""
    agents, import_errors = {}, {}
    for name, (module_name, function_name) in _AGENT_SPECS.items():
        try:
            module = importlib.import_module(module_name)
            agents[name] = getattr(module, function_name)
        except Exception as error:
            import_errors[name] = (
                f"Could not import {function_name} from {module_name}: "
                f"{type(error).__name__}: {error}"
            )
            logger.error(import_errors[name])
    return agents, import_errors


_AGENTS, _IMPORT_ERRORS = _load_agents()


def _validate(name, result):
    """Raise ValueError if the result is not in the agreed format."""
    if name == "quality":
        if not isinstance(result, dict) or not isinstance(result.get("issues"), list):
            raise ValueError('expected a dict with an "issues" list')
        items, required = result["issues"], QUALITY_ITEM_KEYS
    else:
        if not isinstance(result, list):
            raise ValueError(f"expected a list, got {type(result).__name__}")
        items, required = result, REQUIRED_KEYS

    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"item {index} is not a dict")
        missing = required - item.keys()
        if missing:
            raise ValueError(f"item {index} is missing keys: {', '.join(sorted(missing))}")


def _summarize(results):
    summary = {}
    failed, warnings, total = [], [], 0

    for name in _AGENT_SPECS:
        result = results[name]
        count = None

        if isinstance(result, dict) and "error" in result:
            failed.append(name)
        else:
            items = result["issues"] if name == "quality" else result
            internal = [i for i in items if i.get("issue") in _INTERNAL_ISSUES]
            warnings.extend(f"{name}: {i.get('description', i['issue'])}" for i in internal)

            # Only internal errors came back: the agent did not really analyze.
            if internal and len(internal) == len(items):
                failed.append(name)
            else:
                count = len(items) - len(internal)
                total += count

        summary[f"{name}_count"] = count

    summary.update(total_count=total, failed_agents=failed, warnings=warnings)
    return summary


def run_analysis(code):
    """Run the four agents on `code` and return one combined result."""
    if not isinstance(code, str) or not code.strip():
        results = {"bugs": [], "security": [], "quality": {"issues": []}, "optimization": []}
        return {
            "status": "empty",
            "message": "No code to analyze. Write or upload Python code first.",
            **results,
            "summary": _summarize(results),
        }

    results = {}
    for name in _AGENT_SPECS:
        if name not in _AGENTS:
            results[name] = {"error": _IMPORT_ERRORS.get(name, "Agent is not available")}
            continue
        try:
            result = _AGENTS[name](code)
            # Quality Agent reports its own problems (e.g. syntax error) as {"error": ...}
            if isinstance(result, dict) and isinstance(result.get("error"), str):
                results[name] = {"error": result["error"]}
                continue
            _validate(name, result)
            results[name] = result
        except Exception as error:
            logger.exception("Agent '%s' failed", name)
            results[name] = {"error": f"{type(error).__name__}: {error}"}

    summary = _summarize(results)
    failed = summary["failed_agents"]

    if not failed:
        status, message = "success", "All agents finished."
    elif len(failed) < len(_AGENT_SPECS):
        status, message = "partial", f"Some agents failed: {', '.join(failed)}"
    else:
        status, message = "failed", "All agents failed."

    return {"status": status, "message": message, **results, "summary": summary}


if __name__ == "__main__":
    import json

    sample = """import subprocess

def calculate(a,b):
    x = 10
    unused = 50

    subprocess.call("some command", shell=True)

    return a+b
"""
    print(json.dumps(run_analysis(sample), indent=2, ensure_ascii=False, default=str))
