
"""Run an analysis and manage the user's history."""

import json

from fastapi import APIRouter, Depends, HTTPException, Query

from core.orchestrator import run_analysis
from utils.code_fixer import fix_code
from utils.grok_client import GrokAPIError, fix_code_with_ai
from utils.report_generator import SECTIONS, generate_report, report_to_text

from .db import connect
from .deps import current_user
from .schemas import AnalyzeIn, FixIn

router = APIRouter(prefix="/api", tags=["analysis"])


def _detail(row):
    report = json.loads(row["report_json"])
    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "filename": row["filename"],
        "status": row["status"],
        "message": row["message"],
        "code": row["code"],
        "report": report,
        "report_text": report_to_text(report),
    }


def _list_item(row):
    report = json.loads(row["report_json"])
    code = row["code"]

    return {
        "id": row["id"],
        "created_at": row["created_at"],
        "filename": row["filename"],
        "status": row["status"],
        "summary": report["summary"],
        "lines": len(code.splitlines()),
        "preview": next(
            (ln.strip() for ln in code.splitlines() if ln.strip()), ""
        )[:80],
    }


@router.post("/analyze", status_code=201)
def analyze(body: AnalyzeIn, user=Depends(current_user)):
    if not body.code.strip():
        raise HTTPException(400, "Paste or upload some Python code first.")

    analysis = run_analysis(body.code)
    report = generate_report(analysis)

    if not body.save_to_history:
        return {
            "id": None,
            "created_at": None,
            "filename": body.filename,
            "status": analysis["status"],
            "message": analysis["message"],
            "code": body.code,
            "report": report,
            "report_text": report_to_text(report),
            "saved": False,
        }

    with connect() as conn:
        row = conn.execute(
            """
            INSERT INTO analyses
                (user_id, filename, code, status, message, report_json)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING *
            """,
            (
                user["id"],
                body.filename,
                body.code,
                analysis["status"],
                analysis["message"],
                json.dumps(report, default=str),
            ),
        ).fetchone()

    detail = _detail(row)
    detail["saved"] = True
    return detail


def _collect_issues_from_report(report: dict) -> list[dict]:
    collected = []
    for section in SECTIONS:
        sec = report.get(section) or {}
        for item in sec.get("issues") or []:
            if isinstance(item, dict):
                collected.append({
                    "section": section,
                    "line": item.get("line"),
                    "severity": item.get("severity"),
                    "issue": item.get("issue"),
                    "description": item.get("description"),
                    "suggestion": item.get("suggestion"),
                })
    return collected


@router.post("/fix")
def generate_fixed_code(body: FixIn, user=Depends(current_user)):
    if not body.code.strip():
        raise HTTPException(400, "Paste or upload some Python code first.")

    if body.issues is not None:
        issues = [item.model_dump() for item in body.issues]
    else:
        analysis = run_analysis(body.code)
        report = generate_report(analysis)
        issues = _collect_issues_from_report(report)

    if not issues:
        rule_res = fix_code(body.code)
        if rule_res.get("changed"):
            return rule_res
        return {
            "fixed_code": "",
            "changed": False,
            "changes": [],
            "notes": [
                {
                    "en": "No issues were detected to fix.",
                    "ar": "لم يتم اكتشاف أي أخطاء تحتاج إلى تصحيح.",
                }
            ],
        }

    try:
        return fix_code_with_ai(
            body.code,
            issues=issues,
            language=body.language,
        )
    except GrokAPIError as err:
        raise HTTPException(status_code=err.status_code, detail=err.detail) from err


@router.get("/history")
def history(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user=Depends(current_user),
):
    with connect() as conn:
        total = conn.execute(
            "SELECT COUNT(*) AS total FROM analyses WHERE user_id = %s",
            (user["id"],),
        ).fetchone()["total"]

        rows = conn.execute(
            """
            SELECT * FROM analyses
            WHERE user_id = %s
            ORDER BY id DESC
            LIMIT %s OFFSET %s
            """,
            (user["id"], limit, offset),
        ).fetchall()

    return {"total": total, "items": [_list_item(row) for row in rows]}


@router.get("/history/{analysis_id}")
def history_item(analysis_id: int, user=Depends(current_user)):
    with connect() as conn:
        row = conn.execute(
            """
            SELECT * FROM analyses
            WHERE id = %s AND user_id = %s
            """,
            (analysis_id, user["id"]),
        ).fetchone()

    if row is None:
        raise HTTPException(404, "Analysis not found.")

    return _detail(row)


@router.delete("/history/{analysis_id}", status_code=204)
def delete_item(analysis_id: int, user=Depends(current_user)):
    with connect() as conn:
        cur = conn.execute(
            """
            DELETE FROM analyses
            WHERE id = %s AND user_id = %s
            """,
            (analysis_id, user["id"]),
        )

    if cur.rowcount == 0:
        raise HTTPException(404, "Analysis not found.")


@router.delete("/history", status_code=204)
def clear_history(user=Depends(current_user)):
    with connect() as conn:
        conn.execute(
            "DELETE FROM analyses WHERE user_id = %s",
            (user["id"],),
        )
