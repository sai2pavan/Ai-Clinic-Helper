import pytest

from app import chat, learning
from conftest import csrf


@pytest.fixture
def reviewed(clinics, monkeypatch):
    client, db, tokens, ids = clinics
    vector = str([1] + [0] * 767)
    monkeypatch.setattr(learning, "embed", lambda *args, **kwargs: vector)
    monkeypatch.setattr(chat, "embed", lambda *args, **kwargs: vector)
    message_ids = []
    for branch in ids:
        patient = db.execute("INSERT INTO patients(branch_id,name,email) VALUES (%s,'Demo','demo@example.invalid') "
                             "RETURNING id", (branch,)).fetchone()["id"]
        message = db.execute("INSERT INTO messages(branch_id,patient_id,question,answer,language,is_urgent,status) "
                             "VALUES (%s,%s,'Which entrance?','North','en',false,'answered') RETURNING id",
                             (branch, patient)).fetchone()["id"]
        message_ids.append(message)
    page = client.post("/login", data=dict(username=tokens[0], password=tokens[0], csrf=csrf(client.get("/login"))))
    key = csrf(page)
    path = f"/answers/{message_ids[0]}"
    assert client.post(path + "/rating", data=dict(csrf=key, rating="bad")).status_code == 200
    assert client.post(path + "/lesson", data=dict(csrf=key, correction="Use the east entrance.")).status_code == 200
    lesson = db.execute("SELECT * FROM lessons WHERE branch_id=%s AND message_id=%s",
                        (ids[0], message_ids[0])).fetchone()
    return key, message_ids, lesson


def test_lesson_stays_in_its_own_branch(clinics, reviewed, monkeypatch):
    client, db, tokens, ids = clinics
    _, _, lesson = reviewed
    assert (lesson["question"], lesson["wrong_answer"], lesson["is_active"]) == ("Which entrance?", "North", True)
    monkeypatch.setattr(chat, "retrieve", lambda *args: pytest.fail("A lesson hit must skip knowledge retrieval"))
    path = "/chat/" + tokens[0]
    key = csrf(client.get(path))
    client.post(path + "/start", data=dict(csrf=key, name="Demo", email="demo@example.invalid"))
    page = client.post(path + "/ask", data=dict(csrf=key, question="Which door should I use?"))
    assert lesson["correction"] in page.text
    row = db.execute("SELECT source_note FROM messages WHERE branch_id=%s ORDER BY id DESC LIMIT 1",
                     (ids[0],)).fetchone()
    assert row["source_note"] == f"Lesson #{lesson['id']}"
    monkeypatch.setattr(chat, "retrieve", lambda *args: [])
    assert chat.answer_question(dict(branch_id=ids[1], phone="555"), "Which door?")[1] == "pending"


def test_toggle_and_delete(clinics, reviewed, monkeypatch):
    client, _, _, ids = clinics
    key, _, lesson = reviewed
    path = f"/lessons/{lesson['id']}"
    branch = dict(branch_id=ids[0], phone="555")
    monkeypatch.setattr(chat, "retrieve", lambda *args: [])
    for action, status in (("toggle", "pending"), ("toggle", "answered"), ("delete", "pending")):
        assert client.post(f"{path}/{action}", data=dict(csrf=key)).status_code == 200
        assert chat.answer_question(branch, lesson["question"])[1] == status


def test_foreign_admin_cannot_change_reviews(clinics, reviewed):
    client, db, tokens, ids = clinics
    key, messages, lesson = reviewed
    page = client.post("/login", data=dict(username=tokens[1], password=tokens[1], csrf=key))
    key = csrf(page)
    assert lesson["correction"] not in client.get("/lessons").text
    for path, fields in ((f"/answers/{messages[0]}/rating", dict(rating="good")),
                         (f"/answers/{messages[0]}/lesson", dict(correction="Changed")),
                         (f"/lessons/{lesson['id']}/toggle", {}),
                         (f"/lessons/{lesson['id']}/delete", {})):
        assert client.post(path, data=dict(csrf=key, branch_id=ids[0], **fields)).status_code == 404
    assert db.execute("SELECT is_active,correction FROM lessons WHERE id=%s", (lesson["id"],)).fetchone() == {
        "is_active": True, "correction": lesson["correction"]}
    assert db.execute("SELECT rating FROM messages WHERE id=%s", (messages[0],)).fetchone()["rating"] == "bad"


@pytest.mark.parametrize("source", ["answers", "lessons"])
def test_preview_preserves_history(clinics, reviewed, monkeypatch, source):
    client, db, tokens, ids = clinics
    key, messages, lesson = reviewed
    item = messages[0] if source == "answers" else lesson["id"]
    path = f"/{source}/{item}/ask-again"
    monkeypatch.setattr(chat, "retrieve", lambda *args: [])
    def counts():
        return db.execute("SELECT (SELECT count(*) FROM messages WHERE branch_id=%s) AS messages, "
                          "(SELECT count(*) FROM pending_questions WHERE branch_id=%s) AS pending",
                          (ids[0], ids[0])).fetchone()
    before = counts()
    for expected in (lesson["correction"], chat.FALLBACK):
        page = client.post(path, data=dict(csrf=key))
        assert page.status_code == 200
        assert "North" in page.text and expected in page.text
        assert counts() == before
        db.execute("UPDATE lessons SET is_active=false WHERE id=%s", (lesson["id"],))
    assert db.execute("SELECT answer FROM messages WHERE id=%s", (messages[0],)).fetchone()["answer"] == "North"
    page = client.post("/login", data=dict(username=tokens[1], password=tokens[1], csrf=key))
    assert client.post(path, data=dict(csrf=csrf(page))).status_code == 404
