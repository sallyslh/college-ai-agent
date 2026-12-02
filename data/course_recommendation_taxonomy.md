# Course Recommendation Taxonomy — DRAFT PROPOSAL

Built from the real, current catalog (90 active courses, pulled directly from
the database on 2026-08-17). This is a PROPOSAL for review, not yet approved
or applied to any course. Nothing in the database changes until this is
confirmed.

Goal: only include dimensions/values that actually distinguish real courses
in this catalog -- not a generic template.

**Status note (reconciled 2026-08-17):** the real, implementation-ready data
now lives in two sibling files in this same folder:
- `data/recommendation_taxonomy.json` -- the formal, machine-readable schema
  (controlled value lists, questionnaire mapping tables, validation rules).
- `data/course_metadata.json` -- the actual per-course tags for all 90
  courses, built against that schema.

This `.md` file stays as the human-readable design rationale (why each
dimension exists, why some were rejected) and has been updated below to match
what those two JSON files actually contain, including three interest_area
values and three course re-categorizations that came out of that pass.

---

## 1. `interest_area` (pick 1-3 per course)

The raw DB `category` field is reused where it's already coherent, but two
categories mix genuinely unrelated fields and are split below:
- **"Others"** currently mixes Crypto Currencies, Forex Trading, Kindergarten,
  Mobile Maintenance, and Social Media -- five unrelated fields.
- **"Car Electronics"** currently mixes Aluminum (metalwork), Plumbing,
  Motorcycle Repair, and Solar System installation -- four distinct trades,
  not really "car"-specific at all.

Proposed values, each with the real courses that would carry it:

| Value | Real courses |
|---|---|
| `accounting_finance` | Accounting + Taxes, Accounting Level 1, Accounting Level 2, Internal Auditing and Taxes |
| `investing_trading` | Crypto Currencies, Forex Trading |
| `real_estate` | Real Estate Level 1, Real Estate Level 2 (High Ticket) |
| `office_admin` | Administrative Assistant, Executive Secretary, HR, Procurement and Logistics, Proposal Writing and Budgeting |
| `business_management` | Business Development Skills, Business/Project management, Leadership |
| `career_skills` | Employment decision making and Business English skills, Job readiness, Life and employability skills, Life Coach |
| `sales_marketing` | Marketing, Sales Management, Digital Marketing Level 2, Digital Marketing Level 3, Social Media, Content Creation and Branding |
| `beauty_grooming` | Lashes, Makeup, Men Hairdressing, Nail Cares, Skin Care, Women Hairdressing |
| `mechanical_trade` | Motorcycle Repair |
| `metalwork` | Aluminum |
| `plumbing` | Plumbing |
| `solar_energy` | Solar System |
| `programming_development` | Advanced C#, Advanced Java, Advanced Programming, Advanced Python, Angular, ASP.NET, Bug Hunting, Introduction to Programming, Laravel, MERN Stack, Node JS, PHP, Web Design (Front End Web), Web Development Full Stack, Mobile Application Development (Flutter & Dart), Database SQL Server |
| `it_infrastructure` | Cisco CCNA Networks, Computer Maintenance |
| `cybersecurity` | Cyber Security |
| `office_software` | Microsoft Office Training |
| `culinary_baking` | Barista, Cake Design, Chocolate Design, Occidental Cooking, Occidental Sweets, Oriental Cooking, Oriental Sweets, Pastry |
| `visual_design` | 3D MAX, AutoCad 3D, Cinema 4D, Graphic Design (Package), Illustrator, UI/UX, V-Ray |
| `interior_design` | Interior Design (Package) |
| `fashion_tailoring` | Tailoring |
| `jewelry_craft` | Jewelry Design (Matrix), Jewelry Manufacturing |
| `healthcare_assisting` | Dentist Assistant, Health Care, Pharmacy Assistant |
| `fitness_nutrition` | First Aid, Food Safety, Nutrition, Personal Trainer, Sports Nutrition |
| `languages` | Business English |
| `event_hospitality` | Event Planning |
| `early_childhood_education` | Kindergarten |
| `photography` | Photography |
| `construction_surveying` | Quantity Surveyor |
| `device_repair` | Mobile Maintenance |
| `data_science` | Data Management |

*(29 values. This is the biggest, most important dimension -- it's the one
your quiz's existing "interests" question already asks about, so refining it
directly improves what's already live. The last three values were added
during the `course_metadata.json` pass for courses that didn't cleanly fit
any of the original 26: Quantity Surveyor is land-surveying/measurement, not
property sales, so it doesn't belong with `real_estate`/`office_admin`;
Mobile Maintenance is fine precision electronics repair, closer to jewelry
work than to Motorcycle Repair's heavy mechanical work, so it got its own
value instead of sharing `mechanical_trade`; Data Management is
analytical/statistical data-science work, distinct enough from general app
development to warrant separating it from `programming_development`.)*

---

## 2. `work_style` (pick 1-3 per course)

| Value | Meaning | Example real courses |
|---|---|---|
| `creative` | Original design/aesthetic judgment | Design group, Beauty, Cooking (Cake/Chocolate Design), Fashion, Photography, Jewelry, Content Creation |
| `hands_on` | Physical practice/repetition is the core skill | Beauty, trades (metalwork/plumbing/mechanical), Cooking, Fashion, Jewelry, Personal Trainer |
| `analytical` | Working with data/numbers/logic | Accounting, IT/programming, Cyber Security, Data Management, Investing/Trading |
| `technical` | Operating specific tools/software/systems | Programming, IT infrastructure, Design software, Solar installation |
| `people_facing` | Direct, ongoing interaction with clients/others is central | Sales, HR, Executive Secretary, Personal Trainer, Kindergarten, Life Coach, Healthcare assisting, Beauty services |
| `organizational` | Planning, coordinating, structuring | Office admin, Procurement, Event Planning, Project management |
| `precision_detail` | Small errors matter a lot, close attention to detail | Accounting, Jewelry, Programming/Bug Hunting, Auditing |

**Important distinction:** `work_style: technical` describes the *nature* of
the work (operating specific tools/procedures/systems) -- it is NOT the same
as `technical_level` (academic/learning complexity) below. Example: Plumbing
is `work_style: technical` (real tools and systems) but `technical_level:
low` (no heavy academic prerequisite to learn it).

---

## 3. `technical_level` (single value: `low` / `medium` / `high`)

- `high`: Advanced C#/Java/Python, Angular, ASP.NET, Bug Hunting, Laravel, MERN Stack, Node JS, PHP, Cisco CCNA, Cyber Security, Data Management, Database SQL Server, Web Development Full Stack
- `medium`: Introduction to Programming, Advanced Programming, Web Design, Mobile App Dev, Computer Maintenance, Microsoft Office, Design-software group (3D MAX/AutoCAD/Cinema 4D/Illustrator/UI-UX/V-Ray/Graphic Design/Interior Design), Solar System, Accounting group, Real Estate
- `low`: Beauty group, Cooking group, trades (metalwork/plumbing/mechanical), Fashion, Jewelry, Health & Sports group, Office admin/career-skills group, Sales/Marketing group, Languages, Event Planning, Kindergarten, Photography

---

## 4. `hands_on_level` (single value: `low` / `medium` / `high`)

- `high`: Beauty group, trades (metalwork/plumbing/mechanical/solar), Cooking group, Fashion, Jewelry, Personal Trainer, Mobile Maintenance (fine precision repair work, not screen-based)
- `medium`: Design-software group, Photography, Healthcare assisting, First Aid
- `low`: Accounting, IT/programming, office admin, sales/marketing, career-skills, languages, business management, investing/trading

---

## 5. `physical_level` (single value: `low` / `medium` / `high`)

- `high`: trades (metalwork/plumbing/mechanical/solar), Personal Trainer
- `medium`: Beauty group (standing, hands work), Cooking group, Fashion, Jewelry manufacturing
- `low`: everything else (desk/screen-based work)

---

## 6. `social_level` (single value: `low` / `medium` / `high`)

- `high`: Sales, HR, Executive Secretary, Personal Trainer, Kindergarten, Life Coach, Healthcare assisting, Beauty services (client-facing), Event Planning
- `medium`: Office admin, career-skills group, Business management, Marketing/Digital Marketing, Cooking (some client-facing roles like Barista)
- `low`: Programming/IT group, Accounting, Design-software group, Cyber Security, Data Management, investing/trading, trades (solo work)

---

## 7. `goal_fit` (pick 1-3 per course) -- deliberately kept broad

Most vocational courses here genuinely serve multiple goals, so this stays a
light-touch dimension rather than a heavily differentiating one:

- `career_start` -- most courses (this is a vocational college, nearly everything qualifies)
- `career_advancement` -- Advanced-level courses (Advanced C#/Java/Python/Programming, Digital Marketing L3, Real Estate L2, Accounting L2), Leadership, Business management
- `income_generating_skill` -- trades, Beauty, Cooking, Fashion, Jewelry, Photography, freelance-friendly skills (Design, Programming)
- `business_ownership` -- Business/Project management, Business Development Skills, investing/trading, Real Estate, Sales Management
- `personal_interest` -- Cooking (non-professional track), Photography, Languages

*(This dimension is the weakest/least distinguishing one in this catalog --
flagging it as a candidate to drop or simplify if it doesn't add real signal
once we test it against real cases.)*

---

## 8. `gender_default` (single value: `male` / `female` / `neutral`) -- CONFIRMED, live in code

Unlike every other dimension above, this is NOT a matching-quality signal --
it's a real business decision by the college owner about which courses get
proactively *suggested* by default. It is never an eligibility rule: a
student can always ask about or register for any course regardless of
gender. Confirmed through direct discussion (see tests/test_log.md #40):

- **`male`**: Aluminum, Motorcycle Repair, Plumbing, Solar System (heavy
  manual/tools trades), Men Hairdressing (a specific, explicit call --
  confirmed twice after discussing that hairdressing is usually about
  client specialization rather than trainee gender; the owner's real,
  local read of this specific course stands as the deciding input)
- **`female`**: Nail Cares, Lashes, Makeup, Skin Care, Kindergarten
- **`neutral`** (no weighting applied): Women Hairdressing, Jewelry Design,
  Jewelry Manufacturing, and every other course in the catalog

Implemented as a real, deterministic, code-level filter in
`app/services/course_reasoning.py` (`_MALE_DEFAULT_SUGGESTION_TRADES`,
`_FEMALE_DEFAULT_SUGGESTION_COURSES`) -- these courses are removed from the
candidate pool BEFORE the reasoning call ever runs, for a stated student of
the other gender. This is deliberately NOT left to the reasoning prompt as
an instruction -- an earlier attempt to do it that way was tested directly
and found unreliable (0/1 in an isolated test) and destabilized unrelated
reasoning quality, so it was reverted in favor of this real filter.

Also recorded as a real per-course `gender_default` field in
`data/course_metadata.json` for all 90 courses (`student_facing: false` --
same rule as above, never surfaced to a student as a reason they can't take
a course), kept in sync with these code constants by hand since the code is
still the actual enforcement point, not the JSON file.

---

## 9. `avoid` (pick 0+ per student, not per course)

Added during the `course_metadata.json`/`recommendation_taxonomy.json` pass.
Not a course attribute -- a student-side signal (e.g. from "what do you want
to avoid?" in the questionnaire) scored against course attributes already
defined above (mainly `work_style`, `technical_level`, `physical_level`):

`heavy_theory`, `heavy_math`, `heavy_computer_work`, `working_with_people`,
`physical_work`, `healthcare`, `business`, `beauty_fashion`, `cooking`,
`nothing`

---

## 10. `background` (single value per student)

Also new. Captures the student's current situation, meant to be asked as the
first questionnaire question -- doesn't tag courses, only students, and
mainly shapes tone/framing (e.g. "career change" vs "still a student") rather
than filtering or scoring:

`student`, `working_professional`, `career_change`, `career_exploration`,
`learn_something_new`

---

## Fields deliberately NOT included

- **`theoretical_level` / `learning_style`** -- considered, but found to be
  almost perfectly inverse-correlated with `hands_on_level` in this specific
  catalog (nothing here is "high theory AND high hands-on" or vice versa) --
  keeping both would be a redundant dimension with no real distinguishing
  power. Recommend dropping `learning_style` as its own field, per the
  architecture's own "don't add unnecessary dimensions" rule.
- **`mathematical_level`** -- doesn't meaningfully distinguish more than
  ~3-4 courses (mainly Accounting and some IT); not worth a dedicated field.
- **`creative_level`, `precision_level`, `independence_level`** -- these
  overlap heavily with `work_style` values (`creative`, `precision_detail`)
  already covering the same ground -- redundant as separate fields.

---

## Open questions for review

1. Does the `interest_area` split (26 values) feel right, or too granular?
   The alternative is fewer, broader buckets, but several of the current 26
   are genuinely different day-to-day work (e.g. `metalwork` vs `plumbing`
   vs `solar_energy` are all real, distinct trades, not variations of one
   thing).
2. Is `goal_fit` worth keeping as designed, given it's the weakest
   differentiator? Could simplify to just 2-3 values or drop entirely.
3. Any real courses mis-assigned above? I built this from course names +
   category + real content where available, not deep expertise in every
   field -- corrections welcome, especially for the 23 courses with no real
   outline content on file (judged by name/category alone).
