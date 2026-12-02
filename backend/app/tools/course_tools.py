"""
The functions the agent actually calls to answer course questions. Each one
does one job and returns plain data (dicts/lists) -- no database code lives
here, it all goes through database/repositories/.

If a course isn't found, functions return None (or an empty list) instead
of raising -- the agent needs to be able to say "I couldn't find that
course" instead of crashing.
"""

import re
from typing import Optional

from app.database.repositories import courses as courses_repo
from app.database.repositories import branches as branches_repo
from app.database.models import Branch, Course, DeliveryMode
from app.services.branch_coordinates import get_branch_name_ar
from app.services.region_lookup import resolve_region
from app.tools import admission_tools


def _course_summary(course: Course) -> dict:
    """The small set of fields most answers need -- used by several tools
    below so they don't each repeat the same dict."""
    return {
        "name": course.name_en,
        "category_id": course.category_id,
        "hours": course.hours,
        "price_usd": float(course.price_usd),
        "delivery_mode": course.delivery_mode.value,
        "certificate_type": course.certificate_type.value,
    }


def get_course_price(course_name: str) -> Optional[dict]:
    course = courses_repo.get_course_by_name(course_name)
    if not course:
        return None
    return {
        "name": course.name_en,
        "price_usd": float(course.price_usd),
    }


def get_course_hours(course_name: str) -> Optional[dict]:
    course = courses_repo.get_course_by_name(course_name)
    if not course:
        return None
    return {
        "name": course.name_en,
        "hours": course.hours,
    }


def get_course_eligibility(course_name: str) -> Optional[dict]:
    """
    The real eligibility_notes for ONE named course -- age, prior
    knowledge, language ability, whatever's actually on file for it --
    or an explicit statement that none exist, never silence.

    Exists because there was previously no direct way to answer "does
    THIS course have an age/eligibility requirement" -- only
    list_courses_with_age_requirement / list_courses_with_eligibility_
    requirements, which return every course that HAS one, requiring an
    indirect "is it in the list" inference for a single course. That
    indirection is exactly where a real fabrication happened (a specific
    invented age minimum for a course with no real requirement on
    record, confirmed absent from eligibility_notes, course_chunks, AND
    course_metadata.json -- checked all three before concluding this).
    Give the model a direct fact to state instead of an absence to
    infer past.
    """
    course = courses_repo.get_course_by_name(course_name)
    if not course:
        return None
    return {
        "name": course.name_en,
        "eligibility_notes": course.eligibility_notes,
        "has_requirements": bool(course.eligibility_notes),
    }


def get_course_outline(course_name: str) -> Optional[dict]:
    course = courses_repo.get_course_by_name(course_name)
    if not course:
        return None
    chunks = courses_repo.get_outline_chunks(course.name_en)
    prereqs = courses_repo.get_prerequisites(course.id)
    result = {
        "name": course.name_en,
        "hours": course.hours,
        "modules": chunks,  # [{"section": ..., "text": ...}, ...] in order
        # Included here (not just in check_course_prerequisites) so this
        # is impossible to miss when describing what a course covers --
        # relying on the agent to separately remember to check prerequisites
        # proved unreliable.
        "prerequisites": [p.name_en for p in prereqs],
    }
    # Real bug found via manual testing: 23 of ~90 courses have no
    # structured module breakdown on file at all -- modules comes back
    # genuinely empty, not just short. With nothing to say, the agent
    # filled the gap with speculation ("since it's a package, it
    # typically would bundle...") instead of just saying there's no
    # detailed breakdown -- see get_description_chunk's own docstring.
    # A real one-paragraph description exists for every one of these 23
    # courses; only offered here, in its own field, when modules is
    # truly empty -- never blended into "modules" itself, so the agent
    # can be honest about which kind of real content this actually is
    # (a general description, not an itemized outline).
    if not chunks:
        description = courses_repo.get_description_chunk(course.name_en)
        if description:
            result["description"] = description
    return result


def search_courses(query: str) -> list[dict]:
    results = courses_repo.search_courses(query)
    return [_course_summary(c) for c in results]


def search_courses_by_category(category_name: str) -> list[dict]:
    """
    For 'what courses do you have in X area' questions -- searches by
    CATEGORY, not course name text. Use this (in addition to or instead of
    search_courses) whenever the student names a subject/field rather than
    specific course-name words -- category words often don't appear
    literally in any course's own name (e.g. no course is literally named
    'Beauty'), so name-only search wrongly comes back empty for these.
    Real categories: Administrative, Beauty, Car Electronics, Computer/IT,
    Cooking, Design, Fashion, Health & Sports, Jewelry, Languages, Others,
    Photography.
    """
    results = courses_repo.list_courses_by_category(category_name)
    return [_course_summary(c) for c in results]


def list_cheapest_courses(category_name: Optional[str] = None, top_n: int = 5) -> list[dict]:
    """
    Real courses sorted by price, lowest first -- for 'what's your
    cheapest course', 'most affordable option', 'lowest price you have'
    questions, catalog-wide or within one category. Sorts the real,
    complete catalog in code rather than asking you to compare ~90
    prices yourself and risk getting the ordering wrong -- the same
    "guarantee the comparison in code" approach already used elsewhere
    in this codebase (e.g. recommend_courses' own age/delivery
    filtering) instead of trusting a judgment call that doesn't need to
    be one.

    category_name: pass a real category (see search_courses_by_category's
    own list) to scope this to one subject area (e.g. 'cheapest in
    Computer/IT'). Leave unset for the cheapest across the whole catalog.
    """
    courses = courses_repo.list_all_active_courses()
    if category_name:
        lowered = category_name.strip().lower()
        courses = [(c, cat) for c, cat in courses if cat.lower() == lowered]
    ranked = sorted(courses, key=lambda pair: pair[0].price_usd)[:top_n]
    return [
        {**_course_summary(course), "category": category}
        for course, category in ranked
    ]


def find_branch_named_in(text: str) -> Optional[Branch]:
    """A real branch whose own name is literally named in this text (word-
    boundary match, case-insensitive) -- e.g. "byblos" in "I'm in Byblos"
    matches the real Byblos branch directly, the same real-name-matching
    approach course_name_hint.find_named_course already uses for courses."""
    lowered = text.lower()
    for branch in branches_repo.list_branches():
        if re.search(rf"\b{re.escape(branch.name.lower())}\b", lowered):
            return branch
    return None


def find_all_branches_named_in(text: str) -> list[Branch]:
    """
    Every real branch whose own name is literally mentioned in this text
    (deduplicated, in first-seen order) -- for checking what a reply
    ACTUALLY talks about, regardless of which tool call produced it or
    what argument it was given.

    Real bug found via manual testing: a student asked (in Arabic) "is
    there a branch near Saida" -- the branch names themselves only exist
    in Latin script ("Saida"), so even checking the student's own raw
    message for an exact match can't work when they wrote the town name
    in Arabic script. Checking the bot's own reply instead of the
    student's message closes most of that gap (the reply usually still
    names the branch in Latin script even in an Arabic sentence), but
    not all of it -- a second real bug found right after: a reply can
    translate EVERY branch name into Arabic too ("لدينا فرع في صيدا"),
    leaving no Latin text to match at all. Checking each branch's real
    Arabic name (see services/branch_coordinates.get_branch_name_ar)
    alongside its Latin one closes that too -- scanning the FINAL REPLY
    TEXT, not the tool call inputs/outputs, is the one signal that's
    guaranteed to match what the student actually sees, independent of
    tool-call argument, ordering, or which script the reply happens to
    use.

    Real bug found via manual testing, a third round: "Bint Jbeil"'s own
    real Arabic name ("بنت جبيل") literally contains "Byblos"'s real
    Arabic name ("جبيل") as its own whole second word -- a reply naming
    only Bint Jbeil wrongly also matched Byblos, which was never
    mentioned at all. Same class of collision already solved once for
    "Rayak Highway" vs "Rayak" in region_lookup.py: a shorter real name
    that's fully contained, as a whole word, inside a DIFFERENT matched
    branch's longer real name is a false positive, not an independent
    mention -- collected in a first pass (so this doesn't depend on
    which order branches_repo happens to return branches in), then
    filtered out in a second.
    """
    ar_matches: dict[str, Branch] = {}
    found = []
    for branch in branches_repo.list_branches():
        if re.search(rf"\b{re.escape(branch.name.lower())}\b", text.lower()):
            found.append(branch)
            continue
        name_ar = get_branch_name_ar(branch.name)
        if name_ar and re.search(rf"\b{re.escape(name_ar)}\b", text):
            ar_matches[name_ar] = branch

    for name_ar, branch in ar_matches.items():
        if any(name_ar != other and name_ar in other for other in ar_matches):
            continue
        found.append(branch)
    return found


def list_branches_by_region(student_region: Optional[str] = None) -> list[dict]:
    """
    Real branch names, for a plain 'do you have a branch near me' /
    'where are your branches' question with NO course in mind yet --
    find_course_locations requires a real course_name and returns
    nothing usable without one, and there was previously no tool at all
    for a branch question that isn't about a specific course. That gap
    is a real, confirmed bug found via manual testing: with no valid
    tool to call, the agent fabricated an entire listing -- invented
    names like 'CIS College - North Branch 1' plus literal unfilled
    template text ('[Insert Address]', '[Insert Number]') -- rather than
    have nothing real to say.

    student_region: pass whatever the student actually said they are
    near -- a city/town name ("Byblos", "near Saida", "Tripoli area") or
    one of the 4 real region names directly. Resolved against a real
    list of Lebanese towns (see services/region_lookup.py), not left to
    your own geography knowledge -- pass the raw text, don't try to
    convert it to a region yourself first. Leave unset if the student
    hasn't said where they are.

    Real bug found via manual testing: a student who names a town that IS
    itself a real branch (e.g. "I'm in Byblos") got the entire region's
    branch list (all 15 Mount Lebanon branches) dumped on them, instead
    of just the direct, obvious answer -- "yes, Byblos" -- which is what
    they actually asked. When the student's own words literally name a
    real branch, this returns ONLY that one branch; the full region list
    is still returned when there's no exact match (their town has no
    branch of its own, so nearby options are the real answer).

    Only name and region are real, on-file fields -- address and phone
    are not tracked per branch yet (NULL for every branch; see
    data/schema.sql's own note that this is "to be filled in later").
    Never state a specific address or phone for a branch; if asked,
    that's exactly what get_college_contact_info's real, single
    college-wide number/email is for instead.
    """
    if student_region:
        exact = find_branch_named_in(student_region)
        if exact:
            return [{"name": exact.name, "region": exact.region}]

    branches = branches_repo.list_branches(region=resolve_region(student_region))
    return [{"name": b.name, "region": b.region} for b in branches]


def find_course_locations(course_name: str, student_region: Optional[str] = None) -> Optional[dict]:
    """
    student_region: pass whatever the student actually said they are
    near -- a city/town name ("Byblos", "near Saida", "Tripoli area") or
    one of the 4 real region names directly. Resolved against a real
    list of Lebanese towns (see services/region_lookup.py), not left to
    your own geography knowledge -- pass the raw text, don't try to
    convert it to a region yourself first. Leave unset if the student
    hasn't said where they are.
    """
    course = courses_repo.get_course_by_name(course_name)
    if not course:
        return None

    online_available = course.delivery_mode in (
        DeliveryMode.ONLINE,
        DeliveryMode.ON_CAMPUS_ONLINE,
    )
    on_campus_available = course.delivery_mode in (
        DeliveryMode.ON_CAMPUS,
        DeliveryMode.ON_CAMPUS_ONLINE,
    )

    resolved_region = resolve_region(student_region)
    exact_branch = find_branch_named_in(student_region) if student_region else None
    if on_campus_available and exact_branch:
        branches = [exact_branch]
    elif on_campus_available:
        branches = branches_repo.list_branches(region=resolved_region)
    else:
        branches = []

    return {
        "name": course.name_en,
        "online_available": online_available,
        "on_campus_available": on_campus_available,
        "branches": [b.name for b in branches],
        "filtered_by_region": resolved_region,
        # There's no course-to-branch link in the database, so within
        # whatever region was asked for, this is every branch in it, not a
        # verified per-course list. See project_notes.md.
        "note": (
            "Assumed available at all branches in this area -- the source "
            "data doesn't link specific courses to specific branches."
            if on_campus_available
            else None
        ),
    }


def check_course_prerequisites(course_name: str) -> Optional[dict]:
    course = courses_repo.get_course_by_name(course_name)
    if not course:
        return None

    prereqs = courses_repo.get_prerequisites(course.id)
    return {
        "name": course.name_en,
        "prerequisites": [p.name_en for p in prereqs],
        "eligibility_notes": course.eligibility_notes,
    }


def list_courses_with_age_requirement() -> list[dict]:
    """
    For a question specifically about AGE that doesn't name one specific
    course -- e.g. 'which courses do I have to be 18+ for', 'what about if
    I'm 15'. Use this instead of list_courses_with_eligibility_requirements
    for age questions -- it only returns courses whose real note actually
    mentions an age, so a language/prior-knowledge/computer-literacy note
    never gets presented as if it were an age restriction.
    """
    courses = courses_repo.list_courses_with_age_requirement()
    return [
        {"name": c.name_en, "eligibility_notes": c.eligibility_notes}
        for c in courses
    ]


def list_courses_with_eligibility_requirements() -> list[dict]:
    """
    For a GENERAL eligibility question that doesn't name one specific
    course and ISN'T specifically about age -- e.g. 'which courses need
    prior experience', 'what do I need to know before signing up'. For an
    age-specific question, use list_courses_with_age_requirement instead,
    so unrelated notes (language, computer literacy, prior knowledge)
    don't get mixed in as if they were about age. Never pass a placeholder
    like 'all'/'any'/'general' into check_course_prerequisites -- use one
    of these instead, and give the real courses and their real notes, not
    a guess or a blanket 'I couldn't find any' when real matches exist.
    """
    courses = courses_repo.list_courses_with_eligibility_notes()
    return [
        {"name": c.name_en, "eligibility_notes": c.eligibility_notes}
        for c in courses
    ]


def list_courses() -> list[dict]:
    """
    Every active course with its real category name -- used by the
    catalog/browse frontend (Explore page), not the conversational agent.
    """
    return [
        {
            "id": course.id,
            "name": course.name_en,
            "category": category_name,
            "hours": course.hours,
            "price_usd": float(course.price_usd),
            "delivery_mode": course.delivery_mode.value,
            "certificate_type": course.certificate_type.value,
            "has_verified_content": course.has_verified_content,
        }
        for course, category_name in courses_repo.list_all_active_courses()
    ]


def get_course_detail(course_id: int) -> Optional[dict]:
    """
    Full detail for the course detail page: base fields, the real
    certificate explanation (reused from admission_tools so there's one
    source of truth for that sentence), and the real outline -- only when
    has_verified_content is true, so a course with no ingested content
    shows an honest "not yet available" state instead of an empty or
    fabricated outline.
    """
    found = courses_repo.get_course_with_category_by_id(course_id)
    if not found:
        return None
    course, category_name = found

    cert_info = admission_tools.get_certificate_info(course.name_en) or {}

    outline = None
    if course.has_verified_content:
        modules = courses_repo.get_outline_chunks(course.name_en)
        if modules:
            prereqs = courses_repo.get_prerequisites(course.id)
            outline = {
                "modules": modules,
                "prerequisites": [p.name_en for p in prereqs],
            }

    return {
        "id": course.id,
        "name": course.name_en,
        "category": category_name,
        "hours": course.hours,
        "price_usd": float(course.price_usd),
        "delivery_mode": course.delivery_mode.value,
        "certificate_type": course.certificate_type.value,
        "certificate_explanation": cert_info.get("explanation"),
        "has_verified_content": course.has_verified_content,
        "eligibility_notes": course.eligibility_notes,
        "outline": outline,
    }


def compare_courses(course_name_a: str, course_name_b: str) -> Optional[dict]:
    a = courses_repo.get_course_by_name(course_name_a)
    b = courses_repo.get_course_by_name(course_name_b)
    if not a or not b:
        return None
    return {
        "course_a": _course_summary(a),
        "course_b": _course_summary(b),
    }
