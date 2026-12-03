import httpx
from fastapi import HTTPException

from app.config import required


def gemini(setting, method, payload):
    model = required(setting)
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:{method}"
    try:
        response = httpx.post(url, headers={"x-goog-api-key": required("GEMINI_API_KEY")},
                              json=payload, timeout=30)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Gemini is unavailable. Please try again shortly.") from exc
    return response.json()


def embed(text, *, query=False):
    prefix = "task: search result | query: " if query else "title: Clinic information | text: "
    result = gemini("EMBEDDING_MODEL", "embedContent", {
        "content": {"parts": [{"text": prefix + text}]}, "outputDimensionality": 768,
    })
    values = result["embedding"]["values"]
    if len(values) != 768:
        raise HTTPException(503, "Unexpected embedding size.")
    return str(values)
