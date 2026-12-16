from typing import Literal

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.ai import embed
from app.auth import check_csrf, csrf_token, staff, templates
from app.chat import answer_question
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


@router.post("/answers/{message_id}/lesson")
def save_lesson(request: Request, message_id: int, correction: str = Form(max_length=5000), csrf: str = Form()):
    branch_id = staff(request, "branch_admin")["branch_id"]
    check_csrf(request, csrf)
    correction = correction.strip()
    if not correction:
        raise HTTPException(422, "Enter the correct answer.")
    with connect() as db:
        message = db.execute("SELECT question,answer,rating FROM messages WHERE branch_id=%s AND id=%s FOR UPDATE",
                             (branch_id, message_id)).fetchone()
        if not message:
            raise HTTPException(404, "Answer not found.")
        if message["rating"] != "bad":
            raise HTTPException(409, "Mark the answer Bad before saving a correction.")
        changed = db.execute("UPDATE lessons SET correction=%s WHERE branch_id=%s AND message_id=%s",
                             (correction, branch_id, message_id))
        if not changed.rowcount:
            vector = embed(message["question"], query=True)
            db.execute("INSERT INTO lessons (branch_id,message_id,question,wrong_answer,correction,embedding) "
                       "VALUES (%s,%s,%s,%s,%s,%s::vector)",
                       (branch_id, message_id, message["question"], message["answer"], correction, vector))
    return RedirectResponse("/answers", 303)


@router.get("/lessons")
def lessons(request: Request):
    user = staff(request, "branch_admin")
    with connect() as db:
        rows = db.execute("SELECT id,question,correction,is_active FROM lessons WHERE branch_id=%s ORDER BY id DESC",
                          (user["branch_id"],)).fetchall()
    return templates.TemplateResponse(request=request, name="lessons.html",
        context={"rows": rows, "user": user, "csrf": csrf_token(request)})


@router.post("/lessons/{lesson_id}/toggle")
def toggle_lesson(request: Request, lesson_id: int, csrf: str = Form()):
    branch_id = staff(request, "branch_admin")["branch_id"]
    check_csrf(request, csrf)
    with connect() as db:
        result = db.execute("UPDATE lessons SET is_active=NOT is_active WHERE branch_id=%s AND id=%s",
                            (branch_id, lesson_id))
        if not result.rowcount:
            raise HTTPException(404, "Lesson not found.")
    return RedirectResponse("/lessons", 303)


@router.post("/lessons/{lesson_id}/delete")
def delete_lesson(request: Request, lesson_id: int, csrf: str = Form()):
    branch_id = staff(request, "branch_admin")["branch_id"]
    check_csrf(request, csrf)
    with connect() as db:
        result = db.execute("DELETE FROM lessons WHERE branch_id=%s AND id=%s", (branch_id, lesson_id))
        if not result.rowcount:
            raise HTTPException(404, "Lesson not found.")
    return RedirectResponse("/lessons", 303)


def compare(request, csrf, query, item_id):
    user = staff(request, "branch_admin")
    check_csrf(request, csrf)
    with connect() as db:
        row = db.execute(query, (user["branch_id"], item_id)).fetchone()
    if not row:
        raise HTTPException(404, "Question not found.")
    answer, _, _ = answer_question(row, row["question"])
    return templates.TemplateResponse(request=request, name="comparison.html",
        context={"row": row, "answer": answer, "user": user, "csrf": csrf_token(request)})


@router.post("/answers/{message_id}/ask-again")
def ask_message_again(request: Request, message_id: int, csrf: str = Form()):
    return compare(request, csrf,
                   "SELECT m.question,m.answer AS old_answer,b.branch_id,b.phone FROM messages m "
                   "JOIN branches b USING (branch_id) WHERE m.branch_id=%s AND m.id=%s", message_id)


@router.post("/lessons/{lesson_id}/ask-again")
def ask_lesson_again(request: Request, lesson_id: int, csrf: str = Form()):
    return compare(request, csrf,
                   "SELECT l.question,l.wrong_answer AS old_answer,b.branch_id,b.phone FROM lessons l "
                   "JOIN branches b USING (branch_id) WHERE l.branch_id=%s AND l.id=%s", lesson_id)
