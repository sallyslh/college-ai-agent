-- ============================================================
-- App-owned chat transcript + admin takeover state. Independent of
-- Agno's own Postgres session memory (schema `ai.agno_sessions` etc,
-- an internal implementation detail of the agno library) -- this is
-- the app's own source of truth for anything a human needs to read:
-- the admin's live conversation list, the conversation viewer, and
-- (later) a PDF transcript. Agno's own session memory is untouched
-- and keeps working exactly as before, purely for the AI's own
-- context window. Run this AFTER schema.sql.
--
-- PDF/email columns (ended_at, transcript_emailed, transcript_emailed_at)
-- are deliberately NOT included yet -- that work is deferred; add them
-- alongside the /admin/conversations/{id}/end endpoint when it's built.
-- ============================================================

CREATE TABLE conversation_sessions (
    session_id              TEXT PRIMARY KEY,        -- same UUID the frontend generates (utils/session.ts)
    student_name             TEXT,                    -- opportunistic, from ConversationState.customer_name if known
    mobile_number             TEXT,                    -- opportunistic, from ConversationState.mobile_number if known
    human_takeover_active     BOOLEAN NOT NULL DEFAULT FALSE,
    taken_over_at             TIMESTAMPTZ,
    taken_over_by             TEXT,                    -- 'admin' for the shared-password login; a real username if named admin accounts are added later
    created_at                TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at                TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TYPE message_sender AS ENUM ('student', 'assistant', 'admin');

CREATE TABLE conversation_messages (
    id              SERIAL PRIMARY KEY,
    session_id      TEXT NOT NULL REFERENCES conversation_sessions(session_id),
    sender          message_sender NOT NULL,
    content         TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Shared-password admin login -- opaque bearer tokens, same pattern as
-- student_sessions, no admin_id FK since there's one shared identity.
CREATE TABLE admin_sessions (
    token           TEXT PRIMARY KEY,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at      TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_conversation_sessions_updated_at ON conversation_sessions(updated_at DESC);
CREATE INDEX idx_conversation_sessions_takeover ON conversation_sessions(human_takeover_active) WHERE human_takeover_active = TRUE;
CREATE INDEX idx_conversation_messages_session ON conversation_messages(session_id, created_at);
