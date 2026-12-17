import anyio
import httpx
import pytest

from app import ai, chat
from conftest import csrf


@pytest.mark.parametrize("outcomes", [
    ["success"], ["timeout", "success"], ["http_error", "success"],
    ["timeout", "http_error"], ["http_error", "timeout"], ["embedding_error"],
])
def test_patient_model_fallback(clinics, monkeypatch, outcomes):
    client, db, tokens, ids = clinics
    calls = []
    monkeypatch.setenv("ANSWER_MODEL", "primary")
    monkeypatch.setenv("BACKUP_ANSWER_MODEL", "backup")

    async def request_model(url, payload, timeout):
        model = url.split("/models/")[1].split(":")[0]
        if url.endswith(":embedContent"):
            if outcomes == ["embedding_error"]:
                raise httpx.ReadTimeout("Embedding unavailable")
            return {"embedding": {"values": [1] + [0] * 767}}
        assert timeout == 20
        outcome = outcomes[len(calls)]
        calls.append((model, payload))
        if outcome == "timeout":
            raise TimeoutError()
        if outcome == "http_error":
            raise httpx.ConnectError("Service unavailable")
        return {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": "Use the east door."}]}}]}

    monkeypatch.setattr(ai, "request_model", request_model)
    monkeypatch.setattr(chat, "retrieve", lambda *args: [{"content": "Use the east door."}])
    path = "/chat/" + tokens[0]
    key = csrf(client.get(path))
    client.post(path + "/start", data=dict(csrf=key, name="Demo", email="demo@example.invalid"))
    question = "Which entrance should I use?"
    page = client.post(path + "/ask", data=dict(csrf=key, question=question))
    success = outcomes[-1] == "success"
    expected = "Use the east door." if success else chat.FALLBACK
    assert page.status_code == 200 and expected in page.text
    models = [] if outcomes == ["embedding_error"] else ["primary", "backup"][:len(outcomes)]
    assert [model for model, _ in calls] == models
    if len(calls) == 2:
        assert calls[0][1] == calls[1][1]
    rows = db.execute("SELECT m.question,m.answer,m.status,p.id IS NOT NULL AS pending FROM messages m "
                      "LEFT JOIN pending_questions p ON (m.branch_id,m.id)=(p.branch_id,p.message_id) "
                      "WHERE m.branch_id=%s", (ids[0],)).fetchall()
    assert rows == [dict(question=question, answer=expected, status="answered" if success else "pending",
                         pending=not success)]

def test_deadline_cancels_slow_request(monkeypatch):
    async def slow_post(self, url, **kwargs):
        await anyio.sleep_forever()

    monkeypatch.setattr(httpx.AsyncClient, "post", slow_post)
    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    with pytest.raises(TimeoutError):
        anyio.run(ai.request_model, "https://example.invalid", {}, 0.05)
