"""
Course recommendation as a real 3-layer pipeline, not a single similarity
score:

  Layer 1 -- Hard filters (age, delivery mode). Never left to judgment --
             a course a student genuinely cannot take is removed outright,
             not just mentioned as a caveat afterward.
  Layer 2 -- Explicit interest. A real category the student picked (a
             button click, not a guess) is passed to the reasoning layer
             as close to a requirement, not a mild preference.
  Layer 3 -- Real reasoning (course_reasoning.py) over whatever survives
             layers 1-2, grounded in the real catalog, explaining WHY
             each result fits -- including explicitly flagging and
             justifying any result outside the student's selected
             category, never including one silently.

Never invents a course -- every result is a real course that survived a
real reasoning call constrained to the real catalog. See tests/test_log.md
#36-#37 for why this replaced pure embedding-similarity ranking (it had no
signal for subjective requests, and even for concrete ones a thin category
could lose to an unrelated one on incidental word overlap).
"""

from typing import List, Optional

from app.database.repositories import courses as courses_repo
from app.database.models import DeliveryMode
from app.services.course_reasoning import build_course_foundation, reason_and_rank


def recommend_courses(
    goal: str,
    preferred_delivery_mode: Optional[str] = None,
    interests: Optional[List[str]] = None,
    student_age: Optional[int] = None,
    student_gender: Optional[str] = None,
    top_n: int = 3,
) -> dict:
    """
    goal: the student's own words about what they want (e.g. "I know a
    little Python and want to get into AI").
    preferred_delivery_mode: 'on_campus', 'online', or 'on_campus_online' --
    a hard constraint (Layer 1) if given, not just a preference to weigh.
    interests: real category name(s) the student has clearly named or
    picked (e.g. from the quiz's category buttons, or plainly saying "I'm
    into beauty" in chat) -- not a guess at what they might mean. One of:
    Administrative, Beauty, Car Electronics, Computer/IT, Cooking, Design,
    Fashion, Health & Sports, Jewelry, Languages, Others, Photography.
    Treated as close to a requirement (Layer 2) -- results outside this
    category only appear if nothing inside it could plausibly fit, and
    always say so explicitly.
    student_age: pass this whenever the student has stated their age --
    a HARD constraint (Layer 1), same as preferred_delivery_mode. A course
    whose real eligibility_notes requires an older age than this is
    excluded entirely, never just mentioned as a side note.
    student_gender: pass 'female' or 'male' whenever stated or clearly
    implied by context -- never guessed without real signal. Purely
    SUBTRACTIVE, never additive: a small, fixed set of courses in each
    direction (see course_reasoning.py's _MALE_DEFAULT_SUGGESTION_TRADES /
    _FEMALE_DEFAULT_SUGGESTION_COURSES) are removed from consideration for
    a stated student of the other gender -- a real, code-level guarantee,
    not left to the reasoning call. This never BOOSTS or pushes a course
    toward anyone because of their gender, it only ever removes specific
    courses from the other gender's candidate pool. Never an eligibility
    block either way -- a student can still ask about or register for any
    of them directly.
    """
    # ---- Layer 1: hard filters, applied to the whole real catalog first ----
    all_courses = courses_repo.list_all_active_courses()
    eligible_names = set()
    excluded = []

    for course, _category_name in all_courses:
        if preferred_delivery_mode and preferred_delivery_mode != "on_campus_online":
            wanted = DeliveryMode(preferred_delivery_mode)
            if course.delivery_mode not in (wanted, DeliveryMode.ON_CAMPUS_ONLINE):
                excluded.append({
                    "name": course.name_en,
                    "reason": f"Not available as {preferred_delivery_mode.replace('_', ' ')}.",
                })
                continue

        if student_age is not None:
            minimum_age = courses_repo.get_minimum_age(course.eligibility_notes)
            if minimum_age is not None and student_age < minimum_age:
                excluded.append({
                    "name": course.name_en,
                    "reason": f"Requires being {minimum_age}+ years old.",
                })
                continue

        eligible_names.add(course.name_en)

    if not eligible_names:
        return {
            "recommended_course": None,
            "alternative_courses": [],
            "reason": None,
            "potential_issues": [],
            "required_followup": [
                "No real course meets the stated hard constraints (age/delivery mode). "
                "Ask a clarifying question rather than guessing."
            ],
            "candidates": [],
            "excluded": excluded,
        }

    # ---- Layer 2 + 3: real reasoning over the eligible courses, with the ----
    # ---- student's explicit interest passed in as strong context        ----
    foundation, course_by_name = build_course_foundation(
        course_names=eligible_names, student_gender=student_gender
    )
    reasoned = reason_and_rank(goal, foundation, course_by_name, top_n=top_n, interests=interests)

    if not reasoned["matches"]:
        return {
            "recommended_course": None,
            "alternative_courses": [],
            "reason": None,
            "potential_issues": [],
            "required_followup": [
                reasoned["note"]
                or "No real course in the catalog matched this goal closely enough. "
                "Ask a clarifying question rather than guessing."
            ],
            "candidates": [],
            "excluded": excluded,
        }

    candidates = []
    for m in reasoned["matches"]:
        course = course_by_name[m["name"]]
        prereqs = courses_repo.get_prerequisites(course.id)
        potential_issues = []
        if prereqs:
            potential_issues.append(
                "Has a prerequisite: " + ", ".join(p.name_en for p in prereqs)
                + " -- confirm the student has already completed this."
            )
        if course.eligibility_notes:
            potential_issues.append(course.eligibility_notes)

        candidates.append({
            "id": course.id,
            "name": course.name_en,
            "category": m["category"],
            "hours": m["hours"],
            "price_usd": m["price_usd"],
            "delivery_mode": m["delivery_mode"],
            "certificate_type": m["certificate_type"],
            "reason": m["reason"],
            "matched_interest": m["matched_interest"],
            "potential_issues": potential_issues,
        })

    best = candidates[0]
    required_followup = []
    if best["potential_issues"]:
        required_followup.append(
            "Confirm the flagged prerequisite/eligibility point before recommending enrollment."
        )

    return {
        "recommended_course": best["name"],
        "alternative_courses": [c["name"] for c in candidates[1:]],
        "reason": best["reason"],
        "potential_issues": best["potential_issues"],
        "required_followup": required_followup,
        "candidates": candidates,  # full detail on all returned candidates, not just the top pick
        "excluded": excluded,
    }
