"""
Query functions for courses, categories, and prerequisites. This is the
only place that writes raw SQL against the courses/categories/
course_prerequisites tables -- tools/course_tools.py calls these instead
of touching session.py directly.

Note: there is no course<->branch link table in schema.sql. Any question
about which branches offer a given course can't be answered from real
data yet -- see project_notes.md ("assumed available at all 31 branches").
"""

import re
from typing import List, Optional

from app.database.session import get_cursor
from app.database.models import Course

_FILLER_PREFIX_RE = re.compile(r"^(the|a|an)\s+", re.IGNORECASE)
_FILLER_SUFFIX_RE = re.compile(r"\s+(course|class|program)s?$", re.IGNORECASE)


def get_course_by_name(name_en: str) -> Optional[Course]:
    """
    Exact match first (fast, unambiguous). If that fails, falls back to a
    fuzzy match with common filler words stripped ('the Social Media
    course' -> 'Social Media') -- people (and the LLM) rarely say a
    course's exact catalog name. Only trusts the fuzzy match if it's
    unambiguous (exactly one hit); otherwise returns None rather than
    guessing which course was meant.
    """
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT * FROM courses
            WHERE (lower(name_en) = lower(%s) OR name_ar = %s) AND is_active = TRUE
            """,
            (name_en, name_en),
        )
        row = cur.fetchone()
        if row:
            return Course.from_row(row)

    cleaned = _FILLER_SUFFIX_RE.sub("", _FILLER_PREFIX_RE.sub("", name_en)).strip()

    # Whitespace- and parenthesis-insensitive next, tried on both the raw
    # and filler-stripped name -- "Cybersecurity"/"Cybersecurity Course"
    # (no space) should still resolve to the real 'Cyber Security' course
    # rather than fall through to fuzzy search (which does a literal
    # substring match and would miss it too, since there's a space in
    # the middle of the real name) or come back empty. Parentheses
    # stripped on both sides for the same reason -- real bug found via
    # manual testing: a student naturally saying "Interior Design
    # Package" (no parens) didn't resolve to the real 'Interior Design
    # (Package)' course, because "Interior Design Package" was never a
    # literal substring of "Interior Design (Package)" -- the parens
    # break a plain substring match even though every real word matches.
    for candidate_name in {name_en, cleaned} if cleaned else {name_en}:
        with get_cursor() as cur:
            cur.execute(
                """
                SELECT * FROM courses
                WHERE lower(regexp_replace(replace(name_en, ' ', ''), '[()]', '', 'g'))
                    = lower(regexp_replace(replace(%s, ' ', ''), '[()]', '', 'g'))
                AND is_active = TRUE
                """,
                (candidate_name,),
            )
            row = cur.fetchone()
            if row:
                return Course.from_row(row)

    candidates = search_courses(cleaned or name_en)
    return candidates[0] if len(candidates) == 1 else None


def get_course_by_id(course_id: int) -> Optional[Course]:
    with get_cursor() as cur:
        cur.execute("SELECT * FROM courses WHERE id = %s", (course_id,))
        row = cur.fetchone()
        return Course.from_row(row) if row else None


def search_courses(query: str) -> List[Course]:
    """Fuzzy substring match on the English name, for when the caller has
    something like 'cyber' or 'web dev' rather than the exact title."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT * FROM courses WHERE name_en ILIKE %s AND is_active = TRUE ORDER BY name_en",
            (f"%{query}%",),
        )
        return [Course.from_row(row) for row in cur.fetchall()]


def list_courses_by_category(category_name: str) -> List[Course]:
    """ILIKE, not exact match -- 'beauty' should find the 'Beauty' category
    without the caller needing the exact stored spelling."""
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT c.* FROM courses c
            JOIN categories cat ON cat.id = c.category_id
            WHERE cat.name_en ILIKE %s AND c.is_active = TRUE
            ORDER BY c.name_en
            """,
            (f"%{category_name}%",),
        )
        return [Course.from_row(row) for row in cur.fetchall()]


def get_category_name(category_id: int) -> Optional[str]:
    with get_cursor() as cur:
        cur.execute("SELECT name_en FROM categories WHERE id = %s", (category_id,))
        row = cur.fetchone()
        return row["name_en"] if row else None


def get_prerequisites(course_id: int) -> List[Course]:
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT c.* FROM course_prerequisites cp
            JOIN courses c ON c.id = cp.prerequisite_id
            WHERE cp.course_id = %s
            """,
            (course_id,),
        )
        return [Course.from_row(row) for row in cur.fetchall()]


def get_prerequisite_names_by_course() -> dict:
    """
    Every active course's real prerequisite name(s), in one bulk query --
    for giving a reasoning step (see services/course_reasoning.py) real
    awareness of course sequencing, so it doesn't recommend an advanced
    course (e.g. 'Accounting Level 2') as a starting point without
    knowing it genuinely requires another real course first.
    """
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT c.name_en AS course_name, p.name_en AS prerequisite_name
            FROM course_prerequisites cp
            JOIN courses c ON c.id = cp.course_id
            JOIN courses p ON p.id = cp.prerequisite_id
            """
        )
        rows = cur.fetchall()

    by_course: dict = {}
    for row in rows:
        by_course.setdefault(row["course_name"], []).append(row["prerequisite_name"])
    return by_course


def get_courses_requiring(course_id: int) -> List[Course]:
    """The reverse of get_prerequisites() -- real courses that list this
    one as a prerequisite, i.e. a genuine 'what comes after this' link
    from the actual curriculum, for 'what's next' suggestions."""
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT c.* FROM course_prerequisites cp
            JOIN courses c ON c.id = cp.course_id
            WHERE cp.prerequisite_id = %s AND c.is_active = TRUE
            ORDER BY c.name_en
            """,
            (course_id,),
        )
        return [Course.from_row(row) for row in cur.fetchall()]


_AGE_NOTE_RE = re.compile(r"(\d+)\s*years?\s*(old|or older|of age)?", re.IGNORECASE)


def get_minimum_age(eligibility_notes: Optional[str]) -> Optional[int]:
    """
    Pulls the real minimum age out of an eligibility_notes string (e.g.
    'Preferably 18 years or older...' -> 18), for actually enforcing it as
    a hard constraint (see recommendation.py) instead of only mentioning
    it as a side note. Pattern-based, not a hardcoded per-course number,
    so this stays correct if the real notes change or a new course gets
    an age requirement later. Returns None if there's no real note or it
    doesn't contain a recognizable age.
    """
    if not eligibility_notes:
        return None
    match = _AGE_NOTE_RE.search(eligibility_notes)
    return int(match.group(1)) if match else None


def list_courses_with_age_requirement() -> List[Course]:
    """
    Just the courses whose real eligibility_notes actually mentions an age
    (matches a real number of years) -- for a question specifically about
    age, so a language/prior-knowledge/computer-literacy note doesn't get
    presented as if it were an age restriction too. Matched by pattern
    (a number followed by 'year(s)'), not a hardcoded course list, so this
    stays correct if the real notes change or a new course gets an age
    requirement later.
    """
    return [
        c for c in list_courses_with_eligibility_notes()
        if c.eligibility_notes and _AGE_NOTE_RE.search(c.eligibility_notes)
    ]


def list_courses_with_eligibility_notes() -> List[Course]:
    """Every active course that has a real eligibility_notes value (age
    requirement, prior-knowledge requirement, language ability, etc.) --
    for a GENERAL eligibility question that doesn't name one specific
    course (e.g. 'which courses require me to be 18+'). Without this, that
    kind of question has no way to be answered from real data, since
    eligibility_notes is otherwise only ever looked up for one course at a
    time."""
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT * FROM courses
            WHERE is_active = TRUE AND eligibility_notes IS NOT NULL AND eligibility_notes != ''
            ORDER BY name_en
            """
        )
        return [Course.from_row(row) for row in cur.fetchall()]


def get_outline_snippet_by_course(max_chars: int = 500) -> dict:
    """
    A real, genuinely descriptive snippet of outline content per course --
    for building a compact but substantive per-course summary across the
    WHOLE catalog at once (see services/course_reasoning.py), instead of
    dumping every module of every course.

    Concatenates each course's real chunks in original order up to
    max_chars, rather than using only the first chunk -- many courses'
    source material starts with a bare title/metadata line ('Advanced C#
    -- Computer skills -- 15-25 hours') before any real descriptive
    content, so using just chunk #1 starved those courses of real signal
    while others (whose first chunk happened to be substantive) looked
    much more informative for no real reason. A single bulk query, not
    one per course -- this runs against the whole catalog at once.
    """
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT course_name, chunk_text FROM course_chunks
            WHERE source_type = 'outline'
            ORDER BY course_name, id
            """
        )
        rows = cur.fetchall()

    snippets: dict = {}
    for row in rows:
        name = row["course_name"]
        existing = snippets.get(name, "")
        if len(existing) >= max_chars:
            continue
        joined = f"{existing} {row['chunk_text']}".strip() if existing else row["chunk_text"]
        snippets[name] = joined[:max_chars]
    return snippets


def get_certificate_type_counts() -> dict:
    """How many active courses fall into each certificate_type -- the real
    numbers behind a general 'are your certificates ministry approved'
    question, instead of a guess about the whole college."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT certificate_type, COUNT(*) as n FROM courses WHERE is_active = TRUE GROUP BY certificate_type"
        )
        return {row["certificate_type"]: row["n"] for row in cur.fetchall()}


def list_achievement_only_courses() -> List[Course]:
    with get_cursor() as cur:
        cur.execute(
            "SELECT * FROM courses WHERE certificate_type = 'achievement' AND is_active = TRUE ORDER BY name_en"
        )
        return [Course.from_row(row) for row in cur.fetchall()]


def list_all_active_courses() -> List[tuple]:
    """Every active course paired with its real category name, for the
    catalog/browse view. Returns (Course, category_name) tuples since
    Course itself only carries category_id, not the joined name."""
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT c.*, cat.name_en AS category_name
            FROM courses c
            JOIN categories cat ON cat.id = c.category_id
            WHERE c.is_active = TRUE
            ORDER BY cat.name_en, c.name_en
            """
        )
        return [(Course.from_row(row), row["category_name"]) for row in cur.fetchall()]


def get_unique_arabic_display_name(name_en: str) -> str:
    """
    The course's real name_ar if it's actually unique to that one course
    -- falls back to the real name_en otherwise. Real data problem found
    via manual testing: name_ar is populated for every course, but it's
    NOT a distinct identifier for several of them -- e.g. "Advanced
    Python", "PHP", "Node JS", and "Microsoft Office Training" all share
    the exact same generic Arabic label "لغات الكمبيوتر" ("computer
    languages"). Showing that shared label to a student would hide which
    specific course is actually meant -- worse than the English name it
    would replace. Only ever return the Arabic name when it genuinely,
    uniquely identifies this one course; otherwise the real English name
    is the more correct, unambiguous choice, in Arabic conversation or
    not.
    """
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT c1.name_ar
            FROM courses c1
            WHERE lower(c1.name_en) = lower(%s) AND c1.is_active = TRUE AND c1.name_ar IS NOT NULL
            AND NOT EXISTS (
                SELECT 1 FROM courses c2
                WHERE c2.is_active = TRUE AND c2.name_ar = c1.name_ar
                AND lower(c2.name_en) != lower(c1.name_en)
            )
            """,
            (name_en,),
        )
        row = cur.fetchone()
        return row["name_ar"] if row and row["name_ar"] else name_en


def get_course_with_category_by_id(course_id: int) -> Optional[tuple]:
    """Same shape as list_all_active_courses(), scoped to one course --
    for the course detail page."""
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT c.*, cat.name_en AS category_name
            FROM courses c
            JOIN categories cat ON cat.id = c.category_id
            WHERE c.id = %s AND c.is_active = TRUE
            """,
            (course_id,),
        )
        row = cur.fetchone()
        return (Course.from_row(row), row["category_name"]) if row else None


def get_outline_chunks(course_name: str) -> List[dict]:
    """
    The real course content (module by module), for 'what will I learn'
    questions. Only pulls source_type = 'outline' -- 'script' rows are sales
    wording, not facts, and are handled by a different tool later.

    Several real courses have many chunks that all carry the same generic
    section label (usually "Content", from source material with no named
    modules) -- returned separately, that reads as the same heading
    repeated a dozen times. Chunks sharing a section label are merged into
    one entry (text joined in original order) so each real section
    appears exactly once, however many chunks it was split into.
    """
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT section, chunk_text FROM course_chunks
            WHERE course_name = %s AND source_type = 'outline'
            ORDER BY id
            """,
            (course_name,),
        )
        rows = cur.fetchall()

    order: List[str] = []
    merged: dict = {}
    for row in rows:
        section = row["section"] or "Overview"
        if section not in merged:
            merged[section] = []
            order.append(section)
        merged[section].append(row["chunk_text"])

    return [{"section": section, "text": "\n\n".join(merged[section])} for section in order]


def get_description_chunk(course_name: str) -> Optional[str]:
    """
    Real bug found via manual testing: 23 of ~90 courses (Interior
    Design, Web Development Full Stack, Pharmacy Assistant, and 20
    others) have zero 'outline' chunks -- only a 'script' chunk exists
    for them, so get_outline_chunks() correctly (per its own rule about
    not mixing sales wording into facts) returns an empty module list.
    With genuinely nothing to say, the agent filled the gap with
    speculation ("since it's a package, it typically would bundle..."),
    which is exactly the kind of invented content the truthfulness rules
    exist to prevent -- the fix isn't a better excuse for the gap, it's
    giving the agent the REAL content that already exists for these
    courses instead of nothing.

    Deliberately still not merged into get_outline_chunks' own results --
    a script description is a different, less structured kind of fact
    (one paragraph, not itemized modules) and get_course_outline (see
    tools/course_tools.py) keeps it in its own field so the agent can
    describe it honestly as a general description, not dressed up as a
    module breakdown that doesn't really exist for this course.
    """
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT chunk_text FROM course_chunks
            WHERE course_name = %s AND source_type = 'script'
            ORDER BY id
            """,
            (course_name,),
        )
        rows = cur.fetchall()
    if not rows:
        return None
    return "\n\n".join(row["chunk_text"] for row in rows)


def get_cached_whats_next(course_id: int) -> Optional[tuple]:
    """
    (source, course_ids) if this course's /whats-next answer was already
    computed before, else None. See data/whats_next_cache_schema.sql for
    why this is safe to cache indefinitely: whats_next() never looks at
    which student is asking, only the course itself, so the same
    course_id always produces the same answer. Only the real course_ids
    are cached, not their details -- callers re-read current price/hours/
    etc. from `courses` at request time, so this can never serve stale
    course facts, only a stale (equally valid) SET of which courses to
    recommend.
    """
    with get_cursor() as cur:
        cur.execute(
            "SELECT source, course_ids FROM course_whats_next_cache WHERE course_id = %s",
            (course_id,),
        )
        row = cur.fetchone()
    return (row["source"], row["course_ids"]) if row else None


def set_cached_whats_next(course_id: int, source: str, course_ids: List[int]) -> None:
    with get_cursor() as cur:
        cur.execute(
            """
            INSERT INTO course_whats_next_cache (course_id, source, course_ids)
            VALUES (%s, %s, %s)
            ON CONFLICT (course_id) DO UPDATE SET source = EXCLUDED.source, course_ids = EXCLUDED.course_ids, computed_at = now()
            """,
            (course_id, source, course_ids),
        )
