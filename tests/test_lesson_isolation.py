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
