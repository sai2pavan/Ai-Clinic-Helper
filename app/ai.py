import os

import anyio
import httpx
from fastapi import HTTPException

from app.config import required


class ModelUnavailable(HTTPException):
    def __init__(self):
        super().__init__(503, "Gemini is unavailable. Please try again shortly.")


async def request_model(url, payload, timeout):
    with anyio.fail_after(timeout):
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(url, headers={"x-goog-api-key": required("GEMINI_API_KEY")}, json=payload)
            response.raise_for_status()
            return response.json()


def gemini(setting, method, payload):
    if setting == "BACKUP_ANSWER_MODEL":
        model = os.getenv(setting) or "gemini-3.8-flash"
    else:
        model = required(setting)
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:{method}"
    try:
        result = anyio.run(request_model, url, payload, 20 if method == "generateContent" else 90)
    except (httpx.HTTPError, TimeoutError, ValueError) as exc:
        raise ModelUnavailable() from exc
    if not isinstance(result, dict):
        raise ModelUnavailable()
    return result


def embed(text, *, query=False):
    prefix = "task: search result | query: " if query else "title: Clinic information | text: "
    result = gemini("EMBEDDING_MODEL", "embedContent", {
        "content": {"parts": [{"text": prefix + text}]}, "outputDimensionality": 768,
    })
    embedding = result.get("embedding")
    values = embedding.get("values") if isinstance(embedding, dict) else None
    if not isinstance(values, list) or len(values) != 768:
        raise ModelUnavailable()
    return str(values)
