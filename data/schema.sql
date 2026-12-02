-- ============================================================
-- CIS College Agent — Structured Data Schema (PostgreSQL)
-- Phase: Courses, Categories, Branches
-- ============================================================

CREATE TYPE delivery_mode AS ENUM ('on_campus', 'online', 'on_campus_online');
CREATE TYPE certificate_type AS ENUM ('official_ministry', 'achievement');

-- ------------------------------------------------------------
CREATE TABLE categories (
    id          SERIAL PRIMARY KEY,
    name_en     TEXT NOT NULL UNIQUE,           -- e.g. 'Computer/IT', 'Beauty'
    name_ar     TEXT
);

-- ------------------------------------------------------------
CREATE TABLE branches (
    id          SERIAL PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE,           -- e.g. 'Tripoli', 'Achrafieh'
    region      TEXT,                           -- 'North', 'Mount Lebanon', 'South', 'Bekaa'
    address     TEXT,                           -- to be filled in later, per-branch
    phone       TEXT
);

-- ------------------------------------------------------------
CREATE TABLE courses (
    id                   SERIAL PRIMARY KEY,
    category_id          INTEGER NOT NULL REFERENCES categories(id),
    name_en              TEXT NOT NULL,
    name_ar              TEXT,
    hours                INTEGER NOT NULL CHECK (hours > 0),
    price_usd            NUMERIC(8,2) NOT NULL CHECK (price_usd >= 0),
    delivery_mode        delivery_mode NOT NULL DEFAULT 'on_campus',
    certificate_type     certificate_type NOT NULL DEFAULT 'official_ministry',
    has_verified_content BOOLEAN NOT NULL DEFAULT FALSE,  -- TRUE if a real script/outline
                                                            -- was matched and ingested into RAG
    is_active             BOOLEAN NOT NULL DEFAULT TRUE,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_courses_category ON courses(category_id);
CREATE INDEX idx_courses_name_en  ON courses USING gin (to_tsvector('english', name_en));

-- ------------------------------------------------------------
-- Optional, for later: prerequisite relationships between courses
-- (e.g. Advanced Python requires Introduction to Programming)
CREATE TABLE course_prerequisites (
    course_id        INTEGER NOT NULL REFERENCES courses(id),
    prerequisite_id   INTEGER NOT NULL REFERENCES courses(id),
    PRIMARY KEY (course_id, prerequisite_id),
    CHECK (course_id <> prerequisite_id)
);
