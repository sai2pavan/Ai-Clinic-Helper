import pytest
from conftest import csrf
from app.emergency import NOTICE


@pytest.mark.parametrize(("question","lang"), [("I have chest pain","en"), ("सीने में दर्द","hi"), ("ఛాతి నొప్పి","te")])
def test_emergency_message_and_branch_phone(clinics, question, lang):
    client, db, tokens, ids = clinics
    path = "/chat/" + tokens[0]
    key = csrf(client.get(path))
    client.post(path + "/start", data=dict(csrf=key,name="Demo",email="demo@example.invalid"))
    page = client.post(path + "/ask", data=dict(csrf=key,question=question))
    assert NOTICE[lang] + ": 5550100" in page.text
    row = db.execute("SELECT is_urgent,status FROM messages WHERE branch_id=%s",(ids[0],)).fetchone()
    assert row == {"is_urgent": True, "status": "urgent"}
