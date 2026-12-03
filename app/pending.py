from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.auth import check_csrf, csrf_token, staff, templates
from app.db import connect
from app.emailer import send_reply
from app.knowledge import save_knowledge

router = APIRouter(prefix="/pending")
QUERY = """
    SELECT p.*, m.question, t.email, b.name AS branch_name
    FROM pending_questions p
    JOIN messages m ON (m.id,m.branch_id)=(p.message_id,p.branch_id)
    JOIN patients t ON (t.id,t.branch_id)=(m.patient_id,m.branch_id)
    JOIN branches b ON b.branch_id=p.branch_id
    WHERE p.branch_id=%s
"""


def locked(db, branch_id, item_id):
    row = db.execute(QUERY + " AND p.id=%s FOR UPDATE OF p", (branch_id,item_id)).fetchone()
    if not row:
        raise HTTPException(404, "Question not found.")
    return row


@router.get("")
def inbox(request: Request):
    user = staff(request, "branch_admin")
    with connect() as db:
        rows = db.execute(QUERY + " ORDER BY (p.emailed_at IS NOT NULL), p.created_at, p.id",
                          (user["branch_id"],)).fetchall()
    return templates.TemplateResponse(request=request, name="pending.html",
        context={"rows":rows, "user":user, "csrf":csrf_token(request)})


@router.post("/{item_id}/reply")
def reply(request: Request, item_id: int, csrf: str = Form(), answer: str = Form(max_length=5000)):
    branch_id = staff(request, "branch_admin")["branch_id"]
    check_csrf(request, csrf)
    if not answer.strip():
        raise HTTPException(422, "Enter a reply.")
    # Commit the exact text before contacting Resend so a retry uses the same payload.
    with connect() as db:
        row = locked(db, branch_id, item_id)
        if row["reply"] is None:
            db.execute("UPDATE pending_questions SET reply=%s WHERE branch_id=%s AND id=%s",
                       (answer.strip(),branch_id,item_id))
    with connect() as db:
        row = locked(db, branch_id, item_id)
        if row["emailed_at"] is None:
            email_id = send_reply(row["email"], row["branch_name"], row["question"], row["reply"], row["delivery_key"])
            db.execute("UPDATE pending_questions SET emailed_at=now(),email_id=%s WHERE branch_id=%s AND id=%s",
                       (email_id,branch_id,item_id))
            db.execute("UPDATE messages SET status='replied' WHERE branch_id=%s AND id=%s",
                       (branch_id,row["message_id"]))
    return RedirectResponse("/pending",303)


@router.post("/{item_id}/knowledge")
def add_answer(request: Request, item_id: int, csrf: str = Form()):
    branch_id = staff(request, "branch_admin")["branch_id"]
    check_csrf(request, csrf)
    with connect() as db:
        row = locked(db, branch_id, item_id)
        if row["emailed_at"] is None:
            raise HTTPException(409, "Send the reply first.")
        if not row["added_to_knowledge"]:
            save_knowledge(branch_id, row["question"][:200], row["question"] + "\n" + row["reply"], connection=db)
            db.execute("UPDATE pending_questions SET added_to_knowledge=true WHERE branch_id=%s AND id=%s",
                       (branch_id,item_id))
    return RedirectResponse("/pending",303)
