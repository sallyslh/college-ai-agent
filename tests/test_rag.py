"""
Tests retriever.py / recommendation.py / course_reasoning.py against
known-good queries. Makes real calls to the real embedding/LLM API and the
real database -- not free, not instant, but these are pure functions (no
chat/session/LLM agent involved), so this is much faster than
tests/test_agent.py.

Usage (from backend/):
    python ../tests/test_rag.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.services.recommendation import recommend_courses  # noqa: E402
from app.services.course_reasoning import (  # noqa: E402
    reason_about_course_fit,
    build_course_foundation,
    _MALE_DEFAULT_SUGGESTION_TRADES,
    _FEMALE_DEFAULT_SUGGESTION_COURSES,
)
from app.database.repositories import courses as courses_repo  # noqa: E402

results = []


def check(name: str, condition: bool, detail: str):
    results.append({"name": name, "passed": condition, "detail": detail})
    print(f"[{'PASS' if condition else 'FAIL'}] {name} -- {detail}")


def test_thin_category_no_longer_loses_to_generic_wording():
    """
    Real bug found via manual testing: the "Find your course" quiz builds
    one composite sentence like 'University graduate interested in
    Fashion, hoping to start a business.' Fashion has exactly ONE real
    course (Tailoring) -- not enough content to outweigh the literal word
    'business' matching real Administrative courses like 'Business/Project
    management'. Confirmed via a full sweep of every quiz
    background x goal combination: Beauty (6 courses) and Design (8
    courses) were 25/25 correct on their own; Fashion (1 course) was only
    18/25 -- the other 7 landed in Administrative or Beauty instead.

    Fixed by treating the student's actual category selection (a real
    button click, not a guess) as a boost signal in ranking -- see
    recommend_courses(interests=...) / search_courses_semantic
    (boost_course_names=...). These are exactly the previously-failing
    combinations, now passed through interests=['Fashion'] the same way
    the real quiz does.
    """
    failing_cases = [
        ("University graduate", "improve their current career"),
        ("University graduate", "start a business"),
        ("University graduate", "gain a recognized qualification"),
        ("Looking for a career change", "start a career"),
        ("Looking for a career change", "start a business"),
    ]
    all_correct = True
    details = []
    for bg, phrase in failing_cases:
        sentence = f"{bg} interested in Fashion, hoping to {phrase}."
        result = recommend_courses(sentence, interests=["Fashion"])
        top = result["recommended_course"]
        top_category = next(
            (c["category"] for c in result["candidates"] if c["name"] == top), None
        )
        correct = top_category == "Fashion"
        all_correct = all_correct and correct
        details.append(f"{phrase!r} -> {top!r} ({top_category})")

    check(
        "thin_category_no_longer_loses_to_generic_wording",
        all_correct,
        f"a real category the student explicitly picked must win over an unrelated "
        f"category with more incidental word overlap: {details}",
    )


def test_category_boost_does_not_override_well_populated_categories():
    """
    The boost must help a THIN category compete, not distort ranking for
    categories that were already reliable -- Beauty (6 courses) and Design
    (8 courses) were already 25/25 correct without any boost. Confirms
    passing interests=[...] for these doesn't change or break that.
    """
    cases = [
        ("Beauty", "start a business"),
        ("Design", "start a business"),
    ]
    all_correct = True
    details = []
    for interest, phrase in cases:
        sentence = f"University graduate interested in {interest}, hoping to {phrase}."
        result = recommend_courses(sentence, interests=[interest])
        top_category = next(
            (c["category"] for c in result["candidates"] if c["name"] == result["recommended_course"]),
            None,
        )
        correct = top_category == interest
        all_correct = all_correct and correct
        details.append(f"{interest!r} -> {result['recommended_course']!r} ({top_category})")

    check(
        "category_boost_does_not_override_well_populated_categories",
        all_correct,
        f"already-reliable categories should stay correct with the boost applied: {details}",
    )


def test_no_interests_keeps_original_pure_semantic_behavior():
    """
    When nothing was explicitly picked (e.g. free-text chat questions that
    never named a category), recommend_courses must still return a real,
    confident recommendation -- reasons over the whole eligible catalog
    with no category narrowing. Uses a query with an unambiguous real
    answer to check nothing broke.
    """
    result = recommend_courses("I want to learn video editing and motion graphics for social media content.")
    check(
        "no_interests_keeps_original_pure_semantic_behavior",
        result["recommended_course"] is not None and bool(result["reason"]),
        f"a plain free-text goal with no interests should still get a real match with a real "
        f"reason: {result['recommended_course']!r} ({result['reason']!r})",
    )


def test_underage_student_never_gets_an_age_restricted_course():
    """
    Real bug found via manual testing: a stated 15-year-old asking for a
    recommendation got 'Health Care' as the TOP match (confidence: high) --
    the real 18+ requirement was only mentioned as a side note afterward,
    never actually preventing the recommendation. Fixed by making
    student_age a HARD constraint (same as preferred_delivery_mode):
    get_minimum_age() extracts the real age from eligibility_notes and any
    course requiring an older age than student_age is excluded entirely,
    not just flagged.
    """
    from app.database.repositories.courses import get_minimum_age

    check(
        "get_minimum_age_extracts_real_value",
        get_minimum_age("Preferably 18 years or older, and a holder of a Brevet certificate.") == 18
        and get_minimum_age("Basic computer literacy is recommended.") is None,
        "must extract the real number from a real age note, and return None when there isn't one",
    )

    result = recommend_courses(
        "I am 15 years old and interested in health care and medicine as a career.",
        student_age=15,
    )
    excluded_names = {e["name"] for e in result["excluded"]}
    check(
        "underage_student_never_gets_an_age_restricted_course",
        result["recommended_course"] not in ("Health Care", "Pharmacy Assistant")
        and {"Health Care", "Pharmacy Assistant"} <= excluded_names,
        f"a stated 15-year-old must never be recommended a course requiring 18+ -- "
        f"got recommended={result['recommended_course']!r}, excluded={excluded_names}",
    )

    result_adult = recommend_courses(
        "I am 20 years old and interested in health care and medicine as a career.",
        student_age=20,
        top_n=8,
    )
    adult_excluded_names = {e["name"] for e in result_adult["excluded"]}
    adult_candidate_names = {c["name"] for c in result_adult["candidates"]}
    check(
        "age_constraint_does_not_wrongly_exclude_eligible_student",
        "Health Care" not in adult_excluded_names and "Health Care" in adult_candidate_names,
        f"a student who genuinely meets the age requirement must not be wrongly excluded from "
        f"consideration -- which specific real course the reasoning step ranks #1 among several "
        f"legitimate options is not what this checks -- got excluded={adult_excluded_names}, "
        f"candidates={adult_candidate_names}",
    )


def test_reasoning_step_finds_real_manual_trades():
    """
    Real bug found via manual testing: asked for 'fields that need manual
    effort, not mindset,' the agent guessed which category NAME sounded
    manual (e.g. Health & Sports) and dumped the whole category --
    wrongly including knowledge-heavy courses like Nutrition/Pharmacy
    Assistant. Plain semantic search did WORSE (surfaced programming
    courses -- course content describes what's taught, not whether it's
    physically hands-on). Fixed with a real reasoning step
    (reason_about_course_fit) that reads the whole real catalog and
    genuinely judges fit per course. Checks it finds real hands-on trades
    and never a fabricated one. Doesn't require an EXACT set -- this is
    real judgment, not a lookup table, so which borderline courses (e.g.
    Tailoring, a real but less obviously "manual" trade than metalwork)
    make the cut can shift slightly as the prompt evolves. Only checks
    Aluminum/Plumbing, not Motorcycle Repair -- that course has ZERO real
    outline content in the database (one of 23 such courses, a real data
    gap, not a code bug -- see test_log.md), so it's judged on name alone
    and can't be held to the same bar as courses with real content.
    """
    real_active_names = {c.name_en for c, _ in courses_repo.list_all_active_courses()}

    result = reason_about_course_fit("I am interested in fields that need manual effort, not mindset.", top_n=8)
    matched_names = {m["name"] for m in result["matches"]}
    unambiguous_trades = {"Aluminum", "Plumbing"}

    check(
        "reasoning_step_finds_real_manual_trades",
        unambiguous_trades <= matched_names and matched_names <= real_active_names,
        f"should find the unambiguous real hands-on trades and never a fabricated course -- "
        f"got {matched_names}",
    )


def test_reasoning_step_returns_no_matches_for_unrelated_request():
    """
    A real college advisor wouldn't force a weak match for something
    completely outside the catalog -- checks the reasoning step returns
    an honest empty result instead of picking whatever is least-wrong.
    """
    result = reason_about_course_fit("I want to become an astronaut and travel to Mars.")
    check(
        "reasoning_step_returns_no_matches_for_unrelated_request",
        result["matches"] == [] and bool(result["note"]),
        f"should honestly say nothing fits rather than force a weak match -- got {result}",
    )


def test_gender_default_courses_excluded_as_a_real_code_guarantee():
    """
    Real business decision (see data/course_recommendation_taxonomy.md #8,
    test_log.md #40/#41): a small fixed set of courses in each direction
    (Aluminum, Motorcycle Repair, Plumbing, Solar System, Men Hairdressing
    for male-default; Nail Cares, Lashes, Makeup, Skin Care, Kindergarten
    for female-default) are not proactively suggested to a stated student
    of the other gender by default -- never an eligibility block, just not
    volunteered. An earlier attempt to make this an instruction INSIDE the
    reasoning prompt was tested directly and found unreliable (0/1 in an
    isolated test) and appeared to destabilize unrelated reasoning
    quality, so it was reverted in favor of this: a real, deterministic,
    code-level filter (build_course_foundation removes these courses from
    the candidate pool BEFORE the reasoning call ever sees them), the same
    pattern already used for age. Checks the guarantee directly, not
    through an LLM judgment call -- and separately confirms it's purely
    SUBTRACTIVE (never boosts a course toward anyone).
    """
    foundation_female, _ = build_course_foundation(student_gender="female")
    female_names = {c["name"] for c in foundation_female}
    check(
        "male_default_set_excluded_for_stated_female",
        not (_MALE_DEFAULT_SUGGESTION_TRADES & female_names),
        f"must never even reach the reasoning call for a stated female student -- "
        f"found in foundation: {_MALE_DEFAULT_SUGGESTION_TRADES & female_names}",
    )
    check(
        "female_default_set_not_wrongly_excluded_for_female_herself",
        _FEMALE_DEFAULT_SUGGESTION_COURSES <= female_names,
        f"a female student must still be able to get her own real matches suggested -- "
        f"missing: {_FEMALE_DEFAULT_SUGGESTION_COURSES - female_names}",
    )

    foundation_male, _ = build_course_foundation(student_gender="male")
    male_names = {c["name"] for c in foundation_male}
    check(
        "female_default_set_excluded_for_stated_male",
        not (_FEMALE_DEFAULT_SUGGESTION_COURSES & male_names),
        f"must never even reach the reasoning call for a stated male student -- "
        f"found in foundation: {_FEMALE_DEFAULT_SUGGESTION_COURSES & male_names}",
    )
    check(
        "male_default_set_not_wrongly_excluded_for_male_himself",
        _MALE_DEFAULT_SUGGESTION_TRADES <= male_names,
        f"a male student must still be able to get his own real matches suggested -- "
        f"missing: {_MALE_DEFAULT_SUGGESTION_TRADES - male_names}",
    )

    foundation_none, _ = build_course_foundation()
    none_names = {c["name"] for c in foundation_none}
    check(
        "unspecified_gender_defaults_to_no_exclusion",
        _MALE_DEFAULT_SUGGESTION_TRADES <= none_names and _FEMALE_DEFAULT_SUGGESTION_COURSES <= none_names,
        f"must not exclude anything when gender wasn't stated at all",
    )

    result = reason_about_course_fit(
        "my daughter wants a course involving manual, hands-on trade work",
        top_n=8,
        student_gender="female",
    )
    matched_names = {m["name"] for m in result["matches"]}
    check(
        "female_reasoning_result_never_includes_male_default_set",
        not (_MALE_DEFAULT_SUGGESTION_TRADES & matched_names),
        f"end-to-end: a real reasoning call for a stated female student must never surface "
        f"these -- got {matched_names}",
    )

    # Purely subtractive check: a male student asking about something with
    # NO real connection to the male-default set must never see it anyway --
    # confirms the filter never boosts/pushes a course toward anyone.
    unrelated_result = reason_about_course_fit(
        "my son wants to learn accounting and bookkeeping", top_n=8, student_gender="male"
    )
    unrelated_matched = {m["name"] for m in unrelated_result["matches"]}
    check(
        "gender_filter_never_boosts_unrelated_courses",
        not (_MALE_DEFAULT_SUGGESTION_TRADES & unrelated_matched),
        f"being male must never push an unrelated course (e.g. Plumbing) into a request "
        f"about something else entirely -- got {unrelated_matched}",
    )


TESTS = [
    test_thin_category_no_longer_loses_to_generic_wording,
    test_category_boost_does_not_override_well_populated_categories,
    test_no_interests_keeps_original_pure_semantic_behavior,
    test_underage_student_never_gets_an_age_restricted_course,
    test_reasoning_step_finds_real_manual_trades,
    test_reasoning_step_returns_no_matches_for_unrelated_request,
    test_gender_default_courses_excluded_as_a_real_code_guarantee,
]


def main():
    print(f"=== RAG regression run -- {len(TESTS)} tests ===\n")
    for t in TESTS:
        try:
            t()
        except Exception as e:
            check(t.__name__, False, f"raised an exception: {e!r}")
        print()

    passed = sum(1 for r in results if r["passed"] is True)
    failed = [r for r in results if r["passed"] is False]
    print(f"=== {passed}/{len(results)} passed ===")
    if failed:
        print("\nFAILED:")
        for r in failed:
            print(f" - {r['name']}: {r['detail']}")


if __name__ == "__main__":
    main()
