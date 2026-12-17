from contextlib import nullcontext
from secrets import token_hex
import re

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from app import auth, branches, chat, knowledge, learning, pending, reports
from app.config import ROOT, required
from app.main import app


@pytest.fixture
def clinics(monkeypatch):
    with psycopg.connect(required("TEST_DATABASE_URL"), row_factory=dict_row) as db:
        db.execute((ROOT / "schema.sql").read_text(encoding="utf-8"))
        with db.transaction(force_rollback=True):
            for module in (auth, branches, chat, knowledge, learning, pending, reports):
                monkeypatch.setattr(module, "connect", lambda: nullcontext(db))
            tokens = [token_hex(16), token_hex(16)]
            ids = []
            for token in tokens:
                branch = db.execute("INSERT INTO branches(name,phone,chat_token) VALUES (%s,'5550100',%s) RETURNING branch_id",
                                    (token, token)).fetchone()["branch_id"]
                ids.append(branch)
                db.execute("INSERT INTO users(branch_id,username,role,password_hash) VALUES (%s,%s,'branch_admin',%s)",
                           (branch, token, auth.passwords.hash(token)))
            with TestClient(app) as client:
                yield client, db, tokens, ids


def csrf(page):
    return re.search(r'name="csrf" value="([^"]+)"', page.text)[1]
