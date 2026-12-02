-- ============================================================
-- RAG Knowledge Base Schema (no extension needed)
-- Works on your existing local PostgreSQL -- no pgvector required.
-- Run this AFTER schema.sql / seed_data.sql
-- ============================================================

CREATE TABLE course_chunks (
    id            SERIAL PRIMARY KEY,
    chunk_id      TEXT NOT NULL UNIQUE,
    course_id     INTEGER REFERENCES courses(id),
    course_name   TEXT NOT NULL,
    category      TEXT,
    source_type   TEXT NOT NULL,
    section       TEXT,
    chunk_text    TEXT NOT NULL,
    embedding     DOUBLE PRECISION[]     -- a plain array of 1536 numbers, no extension needed
);

CREATE INDEX idx_chunks_course ON course_chunks(course_id);
