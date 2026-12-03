from fastapi import FastAPI

app = FastAPI(title="Apollo Clinics AI Helper")


@app.get("/health")
def health():
    return {"status": "ok"}
