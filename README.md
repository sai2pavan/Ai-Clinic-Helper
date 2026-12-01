# Apollo Clinics AI Helper

An AI chat helper for a multi-branch clinic. Each branch teaches the AI its own information (timings, doctors, prices). Patients ask questions on a chat page and the AI answers only from that branch's knowledge plus common knowledge. When the AI is unsure, it sends the question to the branch, and the branch's corrections become lessons the AI learns from.

## Roles

- **Head office:** creates branches, adds common knowledge, views reports.
- **Branch admin:** manages the branch's knowledge, answers Pending questions, rates answers, writes lessons.
- **Patient:** opens a branch chat link, enters name and email, and asks questions.

## Tech stack

- **Database:** PostgreSQL with pgvector (Neon or Supabase)
- **AI model:** `TODO: write the exact model name after checking the current model list`
- **Email:** `TODO: Resend or Gmail SMTP`
- **Hosting:** `TODO: Vercel or Render`
- **Backend / Frontend:** `TODO`

## Database tables (draft)

Every table carries `branch_id` (nullable only for common knowledge and head office users).

| Table | Main columns |
|---|---|
| `branches` | id, name, phone, chat_token, created_at |
| `users` | id, email, password_hash, role (head_office / branch_admin), branch_id |
| `knowledge` | id, branch_id, scope (branch / common), title, content, source_type (text / pdf / price_list), is_active, created_at |
| `knowledge_chunks` | id, knowledge_id, branch_id, chunk_text, embedding (vector) |
| `patients` | id, branch_id, name, email |
| `messages` | id, branch_id, patient_id, question, answer, language, is_urgent, status, rating (good / bad / null), created_at |
| `pending_questions` | id, branch_id, message_id, patient_email, status, answer, answered_at |
| `lessons` | id, branch_id, question, wrong_answer, correct_answer, embedding (vector), is_active, created_at |

## Key rules

- The AI answers only from the branch's knowledge and common knowledge. A branch's own answer comes first.
- Lessons are checked before knowledge, and a lesson is never used by another branch.
- Urgent symptoms return the emergency message and the branch phone number.
- If there is no answer, the AI says: "Thank you! The clinic will reply to you soon by email." and the question goes to Pending.
- Secrets live in environment variables, never in GitHub.

## Setup

```
TODO: install, environment variables, run, and test commands
```

## Tests

- One branch cannot see another branch's data
- A lesson stays in its own branch
- Urgent symptoms return the emergency message

## Progress

- [ ] Stage 1 (due 3 Dec): branches, knowledge, patient chat, Pending questions
- [ ] Stage 2 (due 7 Dec): ratings and lessons, head office page, polish
