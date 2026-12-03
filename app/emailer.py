import httpx
from fastapi import HTTPException
from app.config import required


def send_reply(recipient, branch, question, reply, delivery_key):
    try:
        result = httpx.post("https://api.resend.com/emails", timeout=20,
            headers={"Authorization": "Bearer " + required("RESEND_API_KEY"),
                     "Idempotency-Key": str(delivery_key)},
            json={"from": required("EMAIL_FROM"), "to": [recipient],
                  "subject": f"{branch} · Reply to your clinic question",
                  "text": f"Your question\n{question}\n\nReply from {branch}\n{reply}"})
        result.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(502, "Email submission failed. Your reply is saved for retry.") from exc
    return result.json()["id"]
