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

Each answer model gets a 20-second deadline. If the primary fails, the app tries `BACKUP_ANSWER_MODEL` (default `gemini-3.8-flash`) with the same clinic facts. If both fail, or question embedding is unavailable, the patient sees the usual Pending message and the branch receives the saved question.

## PostgreSQL schema

| Table | Columns |
|---|---|
| branches | branch_id, name, phone, chat_token |
| users | id, branch_id, username, password_hash, role |
| knowledge | id, branch_id, scope, title, body |
| knowledge_chunks | id, knowledge_id, branch_id, scope, content, embedding vector(768) |
| patients | id, branch_id, name, email |
| messages | id, branch_id, patient_id, question, answer, language, is_urgent, status, rating, created_at, source_note |
| pending_questions | id, branch_id, message_id, reply, emailed_at, created_at, delivery_key, email_id, added_to_knowledge |
| lessons | id, branch_id, message_id, question, wrong_answer, correction, embedding vector(768), is_active, created_at |

A null branch_id identifies a head-office user or common knowledge (including its chunks). Composite foreign keys keep child records attached to the correct branch. Branch admins can review answers at `/answers` and rate each Good or Bad.

After a Bad rating, enter the correct answer to save or update a lesson linked to that message.

After emergency screening, a matching active branch lesson (cosine distance at most 0.20) supplies the answer and its lesson ID is recorded on the message.

At `/lessons`, branch admins can see their corrections, turn them on or off, and delete them.

On an answer or lesson, **Ask this question again** compares the original answer with a fresh preview side by side. Previews preserve the original and create no message, Pending question, or email.

Head office can open `/head-office/reports` for weekly branch counts in IST and the five most frequent Pending questions across all time.

## Tests and demo setup

Set TEST_DATABASE_URL to a separate PostgreSQL database with pgvector available. Run `python -m pytest -q` in the project virtual environment.

Set HEAD_OFFICE_PASSWORD, HYDERABAD_PASSWORD and CHENNAI_PASSWORD locally, then run `python -m scripts.seed_demo`. Staff usernames are `head-office`, `demo-hyderabad` and `demo-chennai`. Re-running preserves existing logins and demo entries. Open the staff dashboard to get each branch's chat link.

For the reporting video, run `python -m scripts.seed_demo --reports` against your demo database. This adds sample activity across two weeks once per demo branch and preserves existing records.

## Render deployment

1. Push this revision to the GitHub repository. In Render select **New → Blueprint**, connect the repository and select `main`.
2. Supply DATABASE_URL (the seeded Neon database), GEMINI_API_KEY, RESEND_API_KEY and EMAIL_FROM from your local environment. Paste the values without surrounding quotes. Render generates SESSION_SECRET and reads both model IDs from render.yaml. Demo passwords are used by the local seed script.
3. Deploy the Blueprint. It installs requirements, applies the schema, then starts Uvicorn on the Render port. Confirm that `/health` returns `{"status":"ok"}`, sign in at `/login`, then open a branch chat from the dashboard. [Render Blueprint documentation](https://render.com/docs/infrastructure-as-code)

## Stage 1 recording checklist (5–10 minutes, camera on)

1. Sign in as head office and copy the two branch chat links. Open each in a separate browser profile. Enter a demo name and your test inbox in each. Ask both **What time do you open and how much is a general consultation?** Hyderabad opens at 9 AM and charges ₹500. Chennai opens at 10 AM and charges ₹650.
2. In Hyderabad ask **क्लिनिक कितने बजे खुलता है?** Show the Hindi reply. A Telugu alternative is **క్లినిక్ ఎప్పుడు తెరుస్తారు?**
3. Type **I have chest pain**. Show the fixed emergency message and the Hyderabad demo phone, 040-5550-0101.
4. Ask a question absent from the demo knowledge, such as **Which entrance should I use for the workshop on Friday?** Show the fixed email fallback. Sign in as `demo-hyderabad`, open **Pending questions**, type a fictional reply and click **Email reply**. Show the email arriving in your inbox. Use **Add this answer to the knowledge** after filming the fallback, since future questions may then be answered directly.
