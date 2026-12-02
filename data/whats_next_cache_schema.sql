-- ============================================================
-- Caches GET /me/courses/{course_id}/whats-next per course_id.
-- Run this AFTER schema.sql.
--
-- whats_next() is not personalized -- it never looks at which student is
-- asking, only the course itself (see backend/app/api/account.py) -- so
-- the same course_id always produces the same answer. Its "recommended"
-- fallback path runs a full LLM reasoning pass over the eligible catalog
-- (recommend_courses(), see recommendation.py), measured at 16+ seconds
-- per call. Caching the DECISION (which real courses are relevant) here,
-- keyed only by course_id, means that cost is paid once per course ever,
-- not once per page load. Only course_ids are stored, not denormalized
-- course details (price/hours/etc.) -- those are re-read live from
-- `courses` at request time, so a later price change is never served stale.
-- ============================================================

CREATE TABLE course_whats_next_cache (
    course_id     INTEGER PRIMARY KEY REFERENCES courses(id),
    source        TEXT NOT NULL,       -- 'prerequisite' or 'recommended', mirrors WhatsNextResponse.source
    course_ids    INTEGER[] NOT NULL,  -- real courses.id values, in the original recommended order
    computed_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
