-- ============================================================
-- Applications Schema
-- Built directly from the real "Admission Application" form fields.
-- Run this AFTER schema.sql / seed_data.sql
-- ============================================================

CREATE TYPE course_timing AS ENUM ('AM', 'PM');
CREATE TYPE lead_source AS ENUM ('cis_lead', 'personal_lead', 'referral_lead');
CREATE TYPE application_status AS ENUM ('draft', 'submitted', 'confirmed', 'cancelled');

CREATE TABLE applications (
    id                          SERIAL PRIMARY KEY,
    student_id_number           TEXT,              -- the college's own internal student ID, assigned separately
    student_full_name           TEXT NOT NULL,
    mother_full_name            TEXT,
    nationality                 TEXT,
    place_of_birth              TEXT,
    birth_record_number         TEXT,               -- "no. of record"
    place_of_residence          TEXT,
    mobile_number               TEXT NOT NULL,
    email                       TEXT,

    course_id                   INTEGER REFERENCES courses(id),
    course_hours_snapshot       INTEGER,            -- hours at time of application (course data can change later)
    course_timing               course_timing,
    course_type                 delivery_mode,       -- reuses the same enum as courses (on_campus / online / on_campus_online)
    instructor_name             TEXT,
    branch_id                   INTEGER REFERENCES branches(id),

    lead_source                 lead_source,
    lead_source_detail          TEXT,               -- the "Specify" field

    course_fees                 NUMERIC(8,2),        -- fee at time of application (snapshot, not live price)
    discount_code               TEXT,
    course_fees_after_discount  NUMERIC(8,2),

    cis_certificate             BOOLEAN DEFAULT FALSE,
    official_certificate        BOOLEAN DEFAULT FALSE,

    remarks                     TEXT,
    status                      application_status NOT NULL DEFAULT 'draft',

    student_signature_date      DATE,
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Up to 4 installment payments per application -- normalized as rows,
-- not 4 separate "1st/2nd/3rd/4th payment" columns
CREATE TABLE application_payments (
    id                SERIAL PRIMARY KEY,
    application_id    INTEGER NOT NULL REFERENCES applications(id),
    payment_number    SMALLINT NOT NULL CHECK (payment_number BETWEEN 1 AND 4),
    amount            NUMERIC(8,2) NOT NULL,
    payment_date      DATE,
    UNIQUE (application_id, payment_number)
);

-- Up to 5 referrals per application -- same normalization approach
CREATE TABLE application_referrals (
    id                SERIAL PRIMARY KEY,
    application_id    INTEGER NOT NULL REFERENCES applications(id),
    referral_number   SMALLINT NOT NULL CHECK (referral_number BETWEEN 1 AND 5),
    name              TEXT,
    mobile_no         TEXT,
    UNIQUE (application_id, referral_number)
);

CREATE INDEX idx_applications_course ON applications(course_id);
CREATE INDEX idx_applications_branch ON applications(branch_id);
CREATE INDEX idx_applications_status ON applications(status);
