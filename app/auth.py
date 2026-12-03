import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import HTTPException, Request
from fastapi.templating import Jinja2Templates

from app.config import ROOT
from app.db import connect

templates = Jinja2Templates(directory=ROOT / "app" / "templates")
passwords = PasswordHasher()
dummy_hash = passwords.hash(secrets.token_urlsafe())


def verify_login(user, password):
    # Use the same expensive hash check for unknown usernames.
    try:
        passwords.verify(user["password_hash"] if user else dummy_hash, password)
    except VerifyMismatchError:
        return False
    return user is not None


def staff(request: Request, role=None):
    with connect() as db:
        user = db.execute(
            "SELECT id, username, role, branch_id FROM users WHERE id = %s",
            (request.session.get("user_id"),),
        ).fetchone()
    if not user:
        raise HTTPException(303, headers={"Location": "/login"})
    if role and user["role"] != role:
        raise HTTPException(403, "This page requires a different staff role.")
    return user


def csrf_token(request):
    return request.session.setdefault("csrf", secrets.token_urlsafe(32))


def check_csrf(request, token):
    expected = request.session.get("csrf")
    if not expected or not secrets.compare_digest(expected.encode(), token.encode()):
        raise HTTPException(403, "Refresh the page and try again.")
