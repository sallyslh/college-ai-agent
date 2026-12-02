-- ============================================================
-- Course Prerequisites & Eligibility Notes
-- Run this AFTER schema.sql and seed_data.sql (77-course version)
-- ============================================================

-- ------------------------------------------------------------
-- PART 1: Course-to-course prerequisites
-- ------------------------------------------------------------

-- EXPLICITLY stated in the "All Programing + IT Courses" coordinator document:
INSERT INTO course_prerequisites (course_id, prerequisite_id) VALUES
    ((SELECT id FROM courses WHERE name_en = 'Advanced C#'),
     (SELECT id FROM courses WHERE name_en = 'Introduction to programming')),
    ((SELECT id FROM courses WHERE name_en = 'Advanced C#'),
     (SELECT id FROM courses WHERE name_en = 'Advanced programming')),
    ((SELECT id FROM courses WHERE name_en = 'Advanced programming'),
     (SELECT id FROM courses WHERE name_en = 'Introduction to programming')),
    ((SELECT id FROM courses WHERE name_en = 'Lavarel'),
     (SELECT id FROM courses WHERE name_en = 'PHP')),
    -- inferred: doc lists "C#" as a requirement for ASP.NET; closest matching
    -- catalog course is "Advanced C#" -- confirm this mapping is correct
    ((SELECT id FROM courses WHERE name_en = 'ASP.NET'),
     (SELECT id FROM courses WHERE name_en = 'Advanced C#'));

-- INFERRED from Level 1 / Level 2 / Level 3 naming convention
-- (not explicitly stated as a prerequisite in any document -- flagging for your confirmation)
INSERT INTO course_prerequisites (course_id, prerequisite_id) VALUES
    ((SELECT id FROM courses WHERE name_en = 'Accounting Level 2'),
     (SELECT id FROM courses WHERE name_en = 'Accounting Level 1')),
    ((SELECT id FROM courses WHERE name_en = 'Real Estate Level 2 (High Ticket)'),
     (SELECT id FROM courses WHERE name_en = 'Real Estate Level 1')),
    ((SELECT id FROM courses WHERE name_en = 'Digital Marketing Level 3 - Advanced'),
     (SELECT id FROM courses WHERE name_en = 'Digital Marketing Level 2 - Intermediate'));

-- ------------------------------------------------------------
-- PART 2: Eligibility notes (age, language, prior experience)
-- ------------------------------------------------------------

ALTER TABLE courses ADD COLUMN eligibility_notes TEXT;

-- EXPLICITLY stated in the Admissions Procedures document:
UPDATE courses SET eligibility_notes =
    'Preferably 18 years or older, and a holder of a Baccalaureate (high school) certificate.'
WHERE name_en IN ('Pharmacy Assistant', 'Dentist Assistant', 'Health Care');

UPDATE courses SET eligibility_notes =
    'Prior basic knowledge of English is preferred before starting this course.'
WHERE name_en = 'Web Development Full Stack';

UPDATE courses SET eligibility_notes =
    'English language ability or basic computer literacy is preferred.'
WHERE name_en IN ('Graphic Design (Package)', 'HR', 'Digital Marketing Level 2 - Intermediate', 'Digital Marketing Level 3 - Advanced');

-- LOGICALLY INFERRED (not explicitly stated -- the source PDF confirmed these
-- courses have a prerequisite but the exact wording was unclear/cut off).
-- Reasoning: computer-based design/drafting software taught from a beginner
-- level, so the baseline assumption is basic computer literacy, matching the
-- same standard the document stated for other software-based courses.
-- (AutoCAD itself was removed from this course list along with the other
-- no-content courses, so it's excluded here -- only 3D MAX, V-Ray, and
-- Interior Design remain from that original cluster.)
UPDATE courses SET eligibility_notes =
    'Basic computer literacy (comfortable using a mouse, keyboard, and general software navigation) is recommended, as this is a computer-based design course taught from a beginner level.'
WHERE name_en IN ('3D MAX', 'V-Ray', 'Interior Design (Package)');
