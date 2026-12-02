-- ============================================================
-- Student accounts + self-tracked course progress
-- Run this AFTER schema.sql / applications_schema.sql
-- ============================================================

CREATE TABLE students (
    id              SERIAL PRIMARY KEY,
    full_name       TEXT NOT NULL,
    email           TEXT NOT NULL UNIQUE,
    password_hash   TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Opaque bearer tokens, not JWTs -- consistent with the rest of this
-- project (just Postgres, no new auth framework). Logout = delete the row.
CREATE TABLE student_sessions (
    token           TEXT PRIMARY KEY,
    student_id      INTEGER NOT NULL REFERENCES students(id),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at      TIMESTAMPTZ NOT NULL
);

-- Self-reported module completion -- not staff-verified. `section` mirrors
-- the real section names returned by get_outline_chunks(), so a student
-- can only ever tick a module that's real course content.
CREATE TABLE student_module_progress (
    id              SERIAL PRIMARY KEY,
    student_id      INTEGER NOT NULL REFERENCES students(id),
    course_id       INTEGER NOT NULL REFERENCES courses(id),
    section         TEXT NOT NULL,
    completed       BOOLEAN NOT NULL DEFAULT FALSE,
    completed_at    TIMESTAMPTZ,
    UNIQUE (student_id, course_id, section)
);

CREATE INDEX idx_student_sessions_student ON student_sessions(student_id);
CREATE INDEX idx_student_module_progress_student_course ON student_module_progress(student_id, course_id);

-- Links applications to the account that submitted them. Existing
-- applications (submitted before accounts existed) stay NULL -- not
-- backfilled, there's no reliable way to match them after the fact.
ALTER TABLE applications ADD COLUMN student_id INTEGER REFERENCES students(id);
CREATE INDEX idx_applications_student ON applications(student_id);
