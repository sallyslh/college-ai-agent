-- ============================================================
-- Escalations -- financial aid / discount requests, human requests,
-- complaints, anything the agent notes for the admissions team instead
-- of handling itself. Run this AFTER schema.sql.
-- ============================================================

CREATE TYPE escalation_status AS ENUM ('open', 'in_progress', 'resolved');

CREATE TABLE escalations (
    id              SERIAL PRIMARY KEY,
    reason          TEXT NOT NULL,
    student_name    TEXT,
    mobile_number   TEXT,
    course_id       INTEGER REFERENCES courses(id),
    session_id      TEXT,
    status          escalation_status NOT NULL DEFAULT 'open',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_escalations_status ON escalations(status);
