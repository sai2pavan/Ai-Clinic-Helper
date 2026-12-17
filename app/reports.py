from fastapi import APIRouter, Query, Request

from app.auth import csrf_token, staff, templates
from app.db import connect

router = APIRouter()


def weekly_branch_stats(weeks=8):
    """Return one row per branch and IST calendar week, including the current week."""
    if not 1 <= weeks <= 52:
        raise ValueError("Choose between 1 and 52 weeks.")
    with connect() as db:
        return db.execute("""
            WITH calendar AS (
                SELECT date_trunc('week', now() AT TIME ZONE 'Asia/Kolkata')::date - 7 * n AS week_start
                FROM generate_series(0, %s::int - 1) AS n
            ), bounds AS (
                SELECT min(week_start)::timestamp AT TIME ZONE 'Asia/Kolkata' AS start_at,
                       (max(week_start) + 7)::timestamp AT TIME ZONE 'Asia/Kolkata' AS end_at
                FROM calendar
            ), answers AS (
                SELECT branch_id, date_trunc('week', created_at AT TIME ZONE 'Asia/Kolkata')::date AS week_start,
                       count(*) AS questions, count(*) FILTER (WHERE rating='good') AS good,
                       count(*) FILTER (WHERE rating='bad') AS bad
                FROM messages CROSS JOIN bounds WHERE created_at >= start_at AND created_at < end_at
                GROUP BY branch_id, week_start
            ), pending AS (
                SELECT branch_id, date_trunc('week', created_at AT TIME ZONE 'Asia/Kolkata')::date AS week_start,
                       count(*) AS total
                FROM pending_questions CROSS JOIN bounds WHERE created_at >= start_at AND created_at < end_at
                GROUP BY branch_id, week_start
            )
            SELECT b.branch_id, b.name, c.week_start, c.week_start + 6 AS week_end,
                   coalesce(a.questions,0) AS questions, coalesce(a.good,0) AS good,
                   coalesce(a.bad,0) AS bad, coalesce(p.total,0) AS pending
            FROM branches b CROSS JOIN calendar c
            LEFT JOIN answers a USING (branch_id, week_start)
            LEFT JOIN pending p USING (branch_id, week_start)
            ORDER BY c.week_start DESC, b.name, b.branch_id
        """, (weeks,)).fetchall()


def top_pending_questions():
    with connect() as db:
        return db.execute("""
            WITH questions AS (
                SELECT regexp_replace(m.question, '^[[:space:]]+|[[:space:]]+$', '', 'g') AS question,
                       p.id, p.created_at, b.name
                FROM pending_questions p
                JOIN messages m ON (m.id,m.branch_id)=(p.message_id,p.branch_id)
                JOIN branches b ON b.branch_id=p.branch_id
            )
            SELECT (array_agg(question ORDER BY created_at DESC, id DESC))[1] AS question,
                   count(*) AS occurrences, array_agg(DISTINCT name ORDER BY name) AS branches
            FROM questions GROUP BY lower(question)
            ORDER BY count(*) DESC, max(created_at) DESC, lower(question) LIMIT 5
        """).fetchall()


@router.get("/head-office/reports")
def reports_page(request: Request, weeks: int = Query(8, ge=1, le=52)):
    user = staff(request, "head_office")
    rows = weekly_branch_stats(weeks)
    return templates.TemplateResponse(request=request, name="reports.html",
        context={"user": user, "csrf": csrf_token(request), "weeks": weeks, "rows": rows,
                 "top_questions": top_pending_questions(),
                 "has_activity": any(row["questions"] or row["pending"] for row in rows)})
