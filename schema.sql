CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS branches (
    branch_id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL,
    phone text NOT NULL,
    chat_token text NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS users (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    branch_id integer UNIQUE REFERENCES branches,
    username text NOT NULL UNIQUE,
    password_hash text NOT NULL,
    role text NOT NULL CHECK (role IN ('head_office', 'branch_admin')),
    CHECK ((role = 'head_office') = (branch_id IS NULL))
);

CREATE TABLE IF NOT EXISTS knowledge (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    branch_id integer REFERENCES branches,
    scope text NOT NULL CHECK (scope IN ('common', 'branch')),
    title text NOT NULL,
    body text NOT NULL,
    CHECK ((scope = 'common') = (branch_id IS NULL)),
    UNIQUE (id, scope),
    UNIQUE (id, branch_id)
);

CREATE TABLE IF NOT EXISTS knowledge_chunks (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    knowledge_id integer NOT NULL,
    branch_id integer REFERENCES branches,
    scope text NOT NULL,
    content text NOT NULL,
    embedding vector(768) NOT NULL,
    CHECK ((scope = 'common') = (branch_id IS NULL)),
    FOREIGN KEY (knowledge_id, scope) REFERENCES knowledge(id, scope) ON DELETE CASCADE,
    FOREIGN KEY (knowledge_id, branch_id) REFERENCES knowledge(id, branch_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS patients (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    branch_id integer NOT NULL REFERENCES branches,
    name text NOT NULL,
    email text NOT NULL,
    UNIQUE (id, branch_id)
);

CREATE TABLE IF NOT EXISTS messages (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    branch_id integer NOT NULL REFERENCES branches,
    patient_id integer NOT NULL,
    question text NOT NULL,
    answer text NOT NULL,
    language text NOT NULL,
    is_urgent boolean NOT NULL,
    status text NOT NULL CHECK (status IN ('answered', 'urgent', 'pending', 'replied')),
    rating text CHECK (rating IN ('good', 'bad')),
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (patient_id, branch_id) REFERENCES patients(id, branch_id),
    UNIQUE (id, branch_id)
);

ALTER TABLE messages ADD COLUMN IF NOT EXISTS source_note text;

CREATE TABLE IF NOT EXISTS pending_questions (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    branch_id integer NOT NULL REFERENCES branches,
    message_id integer NOT NULL UNIQUE,
    reply text,
    emailed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (message_id, branch_id) REFERENCES messages(id, branch_id)
);

-- Also upgrade databases initialized before the Pending reply flow.
ALTER TABLE pending_questions
    ADD COLUMN IF NOT EXISTS delivery_key uuid NOT NULL DEFAULT gen_random_uuid(),
    ADD COLUMN IF NOT EXISTS email_id text,
    ADD COLUMN IF NOT EXISTS added_to_knowledge boolean NOT NULL DEFAULT false;

-- Lessons keep the reviewed answer as it appeared when the correction was saved.
CREATE TABLE IF NOT EXISTS lessons (
    id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    branch_id integer NOT NULL REFERENCES branches,
    message_id integer NOT NULL,
    correction text NOT NULL,
    embedding vector(768) NOT NULL,
    is_active boolean NOT NULL DEFAULT true,
    FOREIGN KEY (message_id, branch_id) REFERENCES messages(id, branch_id)
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema=current_schema()
               AND table_name='lessons' AND column_name='active') THEN
        ALTER TABLE lessons RENAME COLUMN active TO is_active;
    END IF;
END $$;

ALTER TABLE lessons
    ADD COLUMN IF NOT EXISTS question text,
    ADD COLUMN IF NOT EXISTS wrong_answer text,
    ADD COLUMN IF NOT EXISTS created_at timestamptz NOT NULL DEFAULT now();

UPDATE lessons l SET question=m.question, wrong_answer=m.answer
FROM messages m WHERE (l.message_id,l.branch_id)=(m.id,m.branch_id)
AND (l.question IS NULL OR l.wrong_answer IS NULL);

ALTER TABLE lessons ALTER COLUMN question SET NOT NULL, ALTER COLUMN wrong_answer SET NOT NULL;
