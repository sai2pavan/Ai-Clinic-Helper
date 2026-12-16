from typing import Literal

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.auth import check_csrf, csrf_token, staff, templates
from app.db import connect

router = APIRouter()


@router.get("/answers")
def answers(request: Request):
    user = staff(request, "branch_admin")
    with connect() as db:
        rows = db.execute("SELECT id,question,answer,rating FROM messages WHERE branch_id=%s ORDER BY id DESC",
                          (user["branch_id"],)).fetchall()
    return templates.TemplateResponse(request=request, name="answers.html",
        context={"rows": rows, "user": user, "csrf": csrf_token(request)})


@router.post("/answers/{message_id}/rating")
def rate(request: Request, message_id: int, rating: Literal["good", "bad"] = Form(), csrf: str = Form()):
    branch_id = staff(request, "branch_admin")["branch_id"]
    check_csrf(request, csrf)
    with connect() as db:
        result = db.execute("UPDATE messages SET rating=%s WHERE branch_id=%s AND id=%s",
                            (rating, branch_id, message_id))
        if not result.rowcount:
            raise HTTPException(404, "Answer not found.")
    return RedirectResponse("/answers", 303)
