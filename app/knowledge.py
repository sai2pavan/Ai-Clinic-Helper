import textwrap
from contextlib import nullcontext

from fastapi import APIRouter, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse

from app.ai import embed
from app.auth import check_csrf, csrf_token, staff, templates
from app.db import connect
from app.uploads import extract

router = APIRouter(prefix="/knowledge")


def editable(db, item_id, branch_id):
    row = db.execute("SELECT * FROM knowledge WHERE id = %s AND branch_id IS NOT DISTINCT FROM %s",
                     (item_id, branch_id)).fetchone()
    if not row:
        raise HTTPException(404, "Knowledge item not found.")
    return row


def save_knowledge(branch_id, title, body, item_id=None, *, connection=None):
    title, body = title.strip(), body.strip()
    if not title or not body or len(title) > 200 or len(body) > 60000:
        raise HTTPException(422, "Enter a title (up to 200 characters) and text (up to 60,000).")
    if item_id is not None:
        with connect() as db:
            editable(db, item_id, branch_id)
    scope = "common" if branch_id is None else "branch"
    chunks = [f"{title}\n{part}" for part in textwrap.wrap(body, width=1000)]
    vectors = [embed(chunk) for chunk in chunks]
    # Replace the source and its search vectors in a single transaction.
    with (nullcontext(connection) if connection is not None else connect()) as db:
        if item_id is None:
            item_id = db.execute("INSERT INTO knowledge (branch_id,scope,title,body) VALUES (%s,%s,%s,%s) RETURNING id",
                                 (branch_id, scope, title, body)).fetchone()["id"]
        else:
            updated = db.execute("UPDATE knowledge SET title=%s,body=%s WHERE id=%s AND branch_id IS NOT DISTINCT FROM %s",
                                 (title, body, item_id, branch_id))
            if not updated.rowcount:
                raise HTTPException(404, "Knowledge item was removed.")
            db.execute("DELETE FROM knowledge_chunks WHERE knowledge_id=%s AND branch_id IS NOT DISTINCT FROM %s",
                       (item_id, branch_id))
        with db.cursor() as cursor:
            cursor.executemany("INSERT INTO knowledge_chunks (knowledge_id,branch_id,scope,content,embedding) "
                               "VALUES (%s,%s,%s,%s,%s::vector)",
                               [(item_id, branch_id, scope, chunk, vector) for chunk, vector in zip(chunks, vectors)])
    return item_id


@router.get("")
def knowledge_page(request: Request):
    user = staff(request)
    with connect() as db:
        items = db.execute("SELECT id,title,body FROM knowledge WHERE branch_id IS NOT DISTINCT FROM %s ORDER BY id DESC",
                           (user["branch_id"],)).fetchall()
    return templates.TemplateResponse(request=request, name="knowledge.html",
        context={"user": user, "items": items, "csrf": csrf_token(request)})


@router.post("/save")
def save(request: Request, csrf: str = Form(), title: str = Form(), body: str = Form(), item_id: int | None = Form(None)):
    user = staff(request)
    check_csrf(request, csrf)
    save_knowledge(user["branch_id"], title, body, item_id)
    return RedirectResponse("/knowledge", 303)


@router.post("/upload")
def upload(request: Request, file: UploadFile, title: str = Form(), csrf: str = Form()):
    user = staff(request)
    check_csrf(request, csrf)
    save_knowledge(user["branch_id"], title, extract(file))
    return RedirectResponse("/knowledge", 303)


@router.post("/{item_id}/delete")
def delete(request: Request, item_id: int, csrf: str = Form()):
    user = staff(request)
    check_csrf(request, csrf)
    with connect() as db:
        editable(db, item_id, user["branch_id"])
        db.execute("DELETE FROM knowledge WHERE id=%s AND branch_id IS NOT DISTINCT FROM %s", (item_id, user["branch_id"]))
    return RedirectResponse("/knowledge", 303)
