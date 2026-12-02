# CIS College AI Admissions & Sales Agent — Project Handoff

## What this project is

An AI agent for CIS College (a Lebanese vocational training college) that acts as
a course information assistant, admissions advisor, and sales representative --
NOT a generic chatbot over PDFs. It should feel like a knowledgeable human
employee who answers questions directly, qualifies students only when genuinely
useful, and never interrogates people with unnecessary questions.

This document is a handoff. Everything below reflects real decisions and real
tested work, not a plan -- please read the STATUS on each section carefully
before assuming something needs to be built from scratch.

---

## Core UX principle (the most important rule in this whole project)

The agent must NEVER force a customer through a questionnaire before answering
a direct question. "How much is X?" gets an immediate price answer, not a
"what's your background?" gate. Qualification only happens when the student
asks something that genuinely requires it (e.g. "which course is right for
me?"), and even then, one question at a time, using info the student already
volunteered rather than re-asking it.

---

## What's ALREADY BUILT and TESTED (do not redo this work)

### 1. PostgreSQL database -- live, tested, running locally

All of the following has been created, seeded with REAL data extracted from
the college's actual documents, and verified with test queries against a live
PostgreSQL instance:

- **`categories`** -- 12 real course categories
- **`branches`** -- 30 real physical branch locations (found via the college's
  own website), grouped by region (North/Mount Lebanon/South/Bekaa)
- **`courses`** -- 90 real courses (out of an original catalog of 154 -- the
  other ~60 were excluded because we could not find/verify real hours, price,
  or curriculum content for them; see "What was deliberately left out" below).
  Each course has real hours, a calculated price (see pricing note below),
  delivery mode, certificate_type, and an eligibility_notes field.
- **`course_prerequisites`** -- real prerequisite links, explicitly documented
  ones and a few naming-convention-inferred ones (clearly commented as such
  in the SQL)
- **`applications`**, **`application_payments`**, **`application_referrals`**
  -- built directly from the college's real, physical Admission Application
  form (every field matches the paper form; payments/referrals normalized
  into their own tables instead of "1st/2nd/3rd/4th payment" columns)
- **`course_chunks`** -- 571 real chunks of course outline/script content,
  embedded via OpenAI's text-embedding-3-small model, stored as a plain
  DOUBLE PRECISION[] array column (deliberately NOT pgvector -- see below)

All SQL files for the above live in `/data/*.sql` and have been run
successfully, in this order: `schema.sql` -> `seed_data.sql` ->
`prerequisites_and_eligibility.sql` -> `vector_schema_simple.sql` ->
`applications_schema.sql`.

### 2. RAG knowledge base -- built, cleaned, embedded, and search-tested

- 571 chunks, chunked by module/topic (not blind character splitting) from
  real course outlines and sales scripts
- Went through multiple real cleanup passes: stripped all Arabic text
  (garbled on extraction -- see language note below), removed gibberish/
  corrupted chunks, removed copyright-notice boilerplate that had been
  accidentally captured as if it were course content
- 22+ courses that only had Arabic-language source material were manually
  translated into clean English rather than dropped, so no course was lost
- Search logic (cosine similarity, grouped by course so the same course never
  appears twice in results) has been built and verified with real test
  queries -- e.g. asking "aesthetic related courses" correctly surfaced Skin
  Care, Women Hairdressing, Nail Cares, and Photography by MEANING, even
  though none of those course names contain the word "aesthetic"

Files: `backend/app/rag/rag_chunks.json` (the data),
`_generate_embeddings_reference.py` and `_search_courses_reference.py` (the
scripts, already run successfully by the college owner in VSCode locally).

### 3. Sales funnel and admissions -- extracted, NOT yet coded

- The REAL 5-stage funnel (Lead Generation -> Lead Qualification -> Proposal
  -> Enrollment -> Retention), with real KPIs and discount strategies, was
  extracted from the college's actual Sales Funnel Plan document. Never
  invent a different funnel -- this is the real one.
- Real discount policy: maximum 25% discount without approval; anything above
  that requires a financial-aid form. This is an authoritative business rule
  and must be enforced in code, not left to the LLM's judgment.
- Real admissions prerequisites by course type (health courses prefer 18+
  with a baccalaureate; some courses prefer prior English/computer literacy)
  -- already encoded as `eligibility_notes` on the relevant courses.

---

## Current status by area

Everything listed in the original handoff's "not built yet" section here has
since been built. This section replaces that list with what's actually true
now -- check the file's own docstring for the authoritative, up-to-date
detail on any one piece before assuming this summary is still current.

- **`agents/state.py`** -- built. In-memory conversation state, keyed by
  `session_id` (name, course of interest, career goal, sales stage,
  current course topic, gender, draft application id, etc). Still
  intentionally separate from a permanent "leads" business record (see
  "Deliberately deferred" below), and still resets on process restart --
  see that file's own docstring for the reasoning and the note on what
  would need to change to persist it.
- **`tools/*.py`** -- built: `course_tools.py`, `admission_tools.py`,
  `application_tools.py`, `escalation_tools.py` are real and wired into
  the agent. `sales_tools.py` and `branch_tools.py` are orphaned stubs
  from the original plan -- their intended functions ended up living in
  `escalation_tools.py`/`services/sales_funnel.py` and `course_tools.py`
  respectively; see each stub's own docstring.
- **`agents/college_agent.py` + `prompts.py` + `instructions.py`** -- built.
  The system prompt was reorganized: `prompts.py` now holds only identity
  + top-priority rules, `instructions.py` holds the detailed rules grouped
  by concern (truthfulness, tool selection, recommendations, pricing,
  discount/escalation, sales & registration, style). See
  `docs/architecture.md`'s "Prompt structure" section.
- **`services/sales_funnel.py`** -- built, and as of this pass actually
  wired into `api/chat.py`: `infer_stage()` computes the real stage from
  state every turn (was previously dead -- `sales_stage` sat frozen at
  its default forever because nothing wrote to it, and `STAGE_INFO` was
  never read by anything), and `augment_with_stage_context()` hands the
  current stage's real objective/guidance to the agent as background
  context it reasons over -- not a scripted trigger. `check_discount`
  (the 25%-without-approval enforcement) is still unused -- there's no
  admin-side discount-approval flow wired up to it yet. The agent itself
  never calls it, by design (discounts always go through
  `escalate_to_human`).
- **`services/recommendation.py`** -- built. See `services/course_reasoning.py`
  for the shared reasoning step both `recommend_courses` and
  `reason_about_course_fit` use.
- **Frontend** -- built. React/TypeScript app under `frontend/src`: chat,
  course explore/detail/compare, a quiz-based recommendation flow,
  registration form, login/signup + account area, and an admin
  conversation-takeover panel (`AdminConversations`, `AdminConversationView`).
- **`tests/`** -- populated: `test_agent.py`, `test_tools.py`, `test_rag.py`,
  `recommendation_eval.py`, and `test_log.md` (a running log of real
  failures found via manual testing and how each was fixed -- referenced
  throughout the codebase's comments; read it before assuming a "narrow"-
  looking rule is accidental).

Built since the original handoff and not covered by it at all: auth
(student signup/login + admin login), the student account area (`/me` --
applications, progress, recommendations), and the human-takeover flow
(`services/escalation_guard.py`, admin conversation panel, `/chat/{id}/poll`).

---

## Deliberately deferred (do not build unless asked)

We consciously decided to separate "what the chatbot needs to respond well
right now" from "business record-keeping that's useful to the college but
doesn't change the chatbot's behavior in the moment." Deferred items:

- A permanent "leads" table capturing every conversation regardless of
  outcome (for staff follow-up on people who asked questions but never
  applied) -- valuable, but not something the agent itself needs to function.
- Admin dashboards, reporting, analytics.
- Full branch-level course availability (currently: any "on campus" course is
  assumed available at ALL 31 branches, since the source data never linked
  specific courses to specific branches).

---

## Important constraints and decisions (read before changing anything)

- **No pgvector.** It's unavailable on the college owner's local Windows
  PostgreSQL install (confirmed via Stack Builder -- not offered). Rather
  than fight Windows compilation or move to a hosted DB, embeddings are
  stored as plain arrays and compared with in-Python cosine similarity. This
  is fine at 571 chunks (near-instant) -- revisit ONLY if chunk count grows
  into the thousands.
- **English-only RAG content, for now.** Arabic text extracted from PDFs came
  out garbled (wrong Unicode range handling in the extraction tool caused
  broken/reversed characters). Rather than ship broken Arabic, all RAG
  content was translated to clean English, with the intent to add a PROPER
  Arabic layer later, done right, not mixed back into the same chunks.
- **Pricing is calculated, not confirmed**, for most courses. No document
  from the college contained real pricing anywhere. Hours were resolved from
  real course scripts/outlines where they existed; price = hours x a
  category-specific $/hour benchmark chosen to be realistic for the Lebanese
  market. This was an explicit, deliberate decision by the college owner --
  not a guess Claude made unprompted. If real pricing ever becomes available,
  it should override these calculated values.
- **certificate_type conflict, resolved.** Some sales scripts claimed
  "government-recognized certificate" for courses (e.g. Cyber Security) that
  the college's own Admissions Procedures document lists as non-official
  "achievement" certificates. The Admissions Procedures document was treated
  as authoritative; sales script language was overridden.
- **90 of 154 original catalog courses only.** The other ~60 are excluded
  because no real source document (script or outline) could be found/matched
  for them -- only a name and category existed. Do not silently re-add them
  without real content; that would reintroduce guessed/estimated data the
  college owner explicitly asked to exclude ("keep only clear things").

---

## Source documents (for context, not for re-processing)

The original raw college documents (course scripts, outlines, admissions
forms, sales funnel plan, policy documents) were processed extensively by a
previous Claude session to produce everything in `/data`. They are not
included in this handoff folder to keep it lean -- ask the project owner if
you need to re-derive something from a primary source document.

---

## How to pick this up

Read this file, then look at `/data/*.sql` to see the real, live schema.
Every file in `backend/app/` has a docstring describing its exact purpose and
current status -- check those before writing new code so nothing gets
duplicated. A handful of files are orphaned stubs left over from the
original plan (their docstring says "SUPERSEDED" and points to where the
real implementation ended up) -- see "Current status by area" above for
the full list; don't mistake one for unstarted work.

There's no single "next real piece of work" anymore -- the core product
(chat agent, tools, RAG, recommendation, registration, admin takeover,
auth) is built end-to-end. Likely next work, in no particular priority:
a permanent leads table and admin analytics (see "Deliberately deferred"
above), wiring `services/sales_funnel.py::check_discount` into an actual
admin approval flow, real per-branch course availability, and a proper
Arabic RAG layer.
