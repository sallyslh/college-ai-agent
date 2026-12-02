-- ============================================================
-- Applications form expansion: onsite registration also needs a date
-- of birth (to compute age) and a stored ID/passport photo -- neither
-- existed in the original applications_schema.sql, which was built
-- from the physical "Admission Application" form and didn't include
-- them. Run this AFTER applications_schema.sql.
-- ============================================================

ALTER TABLE applications
    ADD COLUMN date_of_birth   DATE,
    ADD COLUMN id_document_path TEXT;  -- server-side file path, not a public URL
