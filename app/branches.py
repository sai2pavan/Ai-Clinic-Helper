import secrets

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from psycopg.errors import UniqueViolation

from app.auth import check_csrf, csrf_token, passwords, staff, templates, verify_login
from app.db import connect

router = APIRouter()


def login_page(request, error=None, status=200):
    return templates.TemplateResponse(request=request, name="login.html",
        context={"csrf": csrf_token(request), "error": error}, status_code=status)


@router.get("/login")
def login_form(request: Request):
    return login_page(request)


@router.post("/login")
def login(request: Request, username: str = Form(), password: str = Form(), csrf: str = Form()):
    check_csrf(request, csrf)
    with connect() as db:
        user = db.execute("SELECT * FROM users WHERE username = %s", (username.strip().lower(),)).fetchone()
    if not verify_login(user, password):
        return login_page(request, "Check your username and password.", 401)
    request.session.clear()
    request.session["user_id"] = user["id"]
    return RedirectResponse("/", 303)


@router.post("/logout")
def logout(request: Request, csrf: str = Form()):
    check_csrf(request, csrf)
    request.session.clear()
    return RedirectResponse("/login", 303)


@router.get("/")
def dashboard(request: Request):
    user = staff(request)
    with connect() as db:
        if user["role"] == "head_office":
            branches = db.execute("SELECT name, phone, chat_token FROM branches ORDER BY name").fetchall()
        else:
            branches = db.execute("SELECT name, phone, chat_token FROM branches WHERE branch_id = %s",
                                  (user["branch_id"],)).fetchall()
    return templates.TemplateResponse(request=request, name="branches.html",
        context={"user": user, "branches": branches, "csrf": csrf_token(request)})


@router.post("/branches")
def create_branch(request: Request, name: str = Form(), phone: str = Form(),
                  username: str = Form(), password: str = Form(min_length=12), csrf: str = Form()):
    staff(request, "head_office")
    check_csrf(request, csrf)
    name, phone, username = name.strip(), phone.strip(), username.strip().lower()
    if not all((name, phone, username)):
        raise HTTPException(422, "Enter a branch name, phone and username.")
    password_hash = passwords.hash(password)
    try:
        with connect() as db:
            branch = db.execute(
                "INSERT INTO branches (name, phone, chat_token) VALUES (%s, %s, %s) RETURNING branch_id",
                (name, phone, secrets.token_urlsafe(32)),
            ).fetchone()
            db.execute("INSERT INTO users (branch_id, username, password_hash, role) "
                       "VALUES (%s, %s, %s, 'branch_admin')", (branch["branch_id"], username, password_hash))
    except UniqueViolation:
        raise HTTPException(409, "Choose another admin username and try again.")
    return RedirectResponse("/", 303)
