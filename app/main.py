import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.branches import router
from app.knowledge import router as knowledge_router
from app.chat import router as chat_router
from app.reports import router as reports_router
from app.learning import router as learning_router
from app.pending import router as pending_router
from app.config import ROOT, required

app = FastAPI(title="Apollo Clinics AI Helper")
app.add_middleware(SessionMiddleware, secret_key=required("SESSION_SECRET"),
                   https_only=bool(os.getenv("RENDER")), same_site="lax", max_age=28800)
app.mount("/static", StaticFiles(directory=ROOT / "app" / "static"), name="static")
app.include_router(router)
app.include_router(knowledge_router)
app.include_router(chat_router)
app.include_router(pending_router)
app.include_router(learning_router)
app.include_router(reports_router)


@app.get("/health")
def health():
    return {"status": "ok"}
