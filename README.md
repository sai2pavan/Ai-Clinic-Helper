# Apollo Clinics AI Helper

## Local setup

From the project root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item -LiteralPath .env.example -Destination .env
```

Set DATABASE_URL in .env to the connection string for a fresh Neon PostgreSQL database. Preserve its TLS parameters. Apply the schema and run the health endpoint:

```powershell
.\.venv\Scripts\python -m scripts.apply_schema
.\.venv\Scripts\python -m uvicorn app.main:app --reload
```

Set SESSION_SECRET to a random secret before starting the web process. Open http://127.0.0.1:8000/health to check the web process. The schema installer checks database connectivity and creates the vector extension.

## Staff login

Set HEAD_OFFICE_PASSWORD in .env and run `.\.venv\Scripts\python -m scripts.create_head_office` from PowerShell. Sign in at `/login` as `head-office`. Creating a branch assigns it a private admin login and a patient chat link. Running the bootstrap script again preserves the existing password.

## Models

The configured answer model is `gemini-3.5-flash-lite`. The embedding model is `gemini-embedding-2` with 768 output dimensions. Set the IDs through ANSWER_MODEL and EMBEDDING_MODEL. [Google model list](https://aistudio.google.com/docs/models) · [Embedding dimensions](https://aistudio.google.com/docs/embeddings#controlling-embedding-size)

## PostgreSQL schema

| Table | Columns |
|---|---|
| branches | branch_id, name, phone, chat_token |
| users | id, branch_id, username, password_hash, role |
| knowledge | id, branch_id, scope, title, body |
| knowledge_chunks | id, knowledge_id, branch_id, scope, content, embedding vector(768) |
| patients | id, branch_id, name, email |
| messages | id, branch_id, patient_id, question, answer, language, is_urgent, status, rating, created_at |
| pending_questions | id, branch_id, message_id, reply, emailed_at, created_at, delivery_key, email_id, added_to_knowledge |
| lessons | id, branch_id, message_id, correction, embedding vector(768), active |

A null branch_id identifies a head-office user or common knowledge (including its chunks). Composite foreign keys keep child records attached to the correct branch. The rating column and lessons table reserve storage for Stage 2.
