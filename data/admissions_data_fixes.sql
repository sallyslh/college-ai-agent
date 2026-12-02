-- ============================================================
-- Fixes found by comparing the real Admissions Application &
-- Admissions Procedures PDFs against the live database.
-- Run this AFTER applications_schema.sql.
-- ============================================================

-- ------------------------------------------------------------
-- FIX 1: wrong certificate level for health courses.
-- The source document says "Brevet", not "Baccalaureate" -- Brevet is an
-- earlier, lower certificate. Saying Baccalaureate could wrongly turn away
-- a student who is actually eligible.
-- ------------------------------------------------------------
UPDATE courses SET eligibility_notes =
    'Preferably 18 years or older, and a holder of a Brevet certificate.'
WHERE name_en IN ('Pharmacy Assistant', 'Health Care');

-- ------------------------------------------------------------
-- FIX 2: Dentist Assistant was never mentioned in the source document at
-- all (it only names "pharmacy assistant" and "nurse assistant"). The old
-- note was a guess presented as fact -- clearing it is more honest than
-- guessing again.
-- ------------------------------------------------------------
UPDATE courses SET eligibility_notes = NULL
WHERE name_en = 'Dentist Assistant';

-- ------------------------------------------------------------
-- FIX 3: Web Development's note wrongly said "English" -- the source
-- document's actual requirement is prior knowledge of a programming
-- language. Also adding the same correct note to Mobile Application
-- Development, which the document names as needing the same thing but
-- never had any note at all.
-- ------------------------------------------------------------
UPDATE courses SET eligibility_notes =
    'Prior basic knowledge of a programming language is preferred before starting this course.'
WHERE name_en IN ('Web Development Full Stack', 'Mobile Application Development (Flutter & Dart)');

-- ------------------------------------------------------------
-- FIX 4: the real paper form has a "Certificate Stamp" choice (CIS or
-- Student) on page 2 that was never added as a column.
-- ------------------------------------------------------------
CREATE TYPE certificate_stamp_type AS ENUM ('cis', 'student');
ALTER TABLE applications ADD COLUMN certificate_stamp certificate_stamp_type;
