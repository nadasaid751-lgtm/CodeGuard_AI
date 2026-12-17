"""
Report Generator - CodeGuard AI (Task 7)

generate_report(results) takes the dictionary returned by
core.orchestrator.run_analysis and builds an organized report.
All numbers are calculated from the real results.
"""

SECTIONS = ("bugs", "security", "quality", "optimization")
TITLES = {
    "bugs": "Bug Detection Report",
    "security": "Security Report",
    "quality": "Code Quality Report",
    "optimization": "Optimization Report",
}


def _section(name, data):
    """Normalize one agent result to {"error", "score", "issues", "count"}."""
    if isinstance(data, dict) and "error" in data:
        return {"title": TITLES[name], "error": str(data["error"]),
                "score": None, "issues": [], "count": None}
    if name == "quality":
        data = data if isinstance(data, dict) else {}
        issues = data.get("issues") if isinstance(data.get("issues"), list) else []
        score = data.get("score")
        score = float(score) if isinstance(score, (int, float)) else None
    else:
        issues = data if isinstance(data, list) else []
        score = None
    return {"title": TITLES[name], "error": None, "score": score,
            "issues": issues, "count": len(issues)}


def _recommendation(sections):
    notes = []
    failed = [n for n, s in sections.items() if s["error"]]
    if failed:
        notes.append("Some agents could not finish (" + ", ".join(failed)
                     + "), so those parts are not covered by this report.")
    high_security = [i for i in sections["security"]["issues"]
                     if str(i.get("severity", "")).lower() == "high"]
    if high_security:
        notes.append("High severity security findings were detected. "
                     "Review them before using this code.")
    elif sections["security"]["count"]:
        notes.append("Review the security findings; not every finding is a confirmed vulnerability.")
    if sections["bugs"]["count"]:
        notes.append("Fix the reported bugs and warnings first.")
    if sections["optimization"]["count"]:
        notes.append("Optimization suggestions are optional improvements.")
    score = sections["quality"]["score"]
    if score is not None and score < 7:
        notes.append("The code quality score is low; consider improving naming and documentation.")
    if not notes:
        notes.append("No issues were found within the scope of these tools. "
                     "This does not guarantee the code is correct or secure.")
    return notes


def generate_report(results):
    """Build the final report dictionary from the orchestrator results."""
    results = results if isinstance(results, dict) else {}
    sections = {name: _section(name, results.get(name)) for name in SECTIONS}
    counts = {name: sections[name]["count"] for name in SECTIONS}
    total = sum(c for c in counts.values() if c is not None)
    return {
        "status": results.get("status", "unknown"),
        "summary": {
            "bugs_count": counts["bugs"],
            "security_count": counts["security"],
            "quality_score": sections["quality"]["score"],
            "quality_count": counts["quality"],
            "optimization_count": counts["optimization"],
            "total_count": total,
            "failed_agents": [n for n in SECTIONS if sections[n]["error"]],
        },
        **sections,
        "recommendation": _recommendation(sections),
    }


def _fmt_count(count, singular, plural):
    return "Not available (agent failed)" if count is None else f"{count} {singular if count == 1 else plural}"


def report_to_text(report):
    """Plain-text version of the report (for display or download)."""
    s = report["summary"]
    score = "Not available" if s["quality_score"] is None else f"{s['quality_score']}/10"
    lines = [
        "========== CodeGuard AI Report ==========", "",
        "Bug Detection:", _fmt_count(s["bugs_count"], "Issue Found", "Issues Found"), "",
        "Security Analysis:", _fmt_count(s["security_count"], "Security Warning", "Security Warnings"), "",
        "Code Quality:", f"Score: {score}", "",
        "Optimization:", _fmt_count(s["optimization_count"], "Suggestion Found", "Suggestions Found"), "",
        "=========================================", "",
    ]
    for name in SECTIONS:
        sec = report[name]
        lines += [sec["title"], "-" * len(sec["title"])]
        if sec["error"]:
            lines += [f"Agent failed: {sec['error']}", ""]
            continue
        if not sec["issues"]:
            lines += ["No findings.", ""]
            continue
        for i in sec["issues"]:
            lines.append(f"- Line {i.get('line')}: {i.get('issue')} [{i.get('severity')}]")
            lines.append(f"    {i.get('description')}")
            lines.append(f"    Suggestion: {i.get('suggestion')}")
            if i.get("optimized_code"):
                lines.append(f"    Optimized code: {i['optimized_code']}")
        lines.append("")
    lines.append("Recommendation")
    lines.append("--------------")
    lines += [f"- {n}" for n in report["recommendation"]]
    return "\n".join(lines)
