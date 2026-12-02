"""
Real semantic search over course_chunks -- finds courses by MEANING, not
just matching words. This logic was already proven against real queries in
a prior session (e.g. "aesthetic related courses" correctly returned Skin
Care, Women Hairdressing, Nail Cares, and Photography, none of which
contain the word "aesthetic"). This file wraps that same proven logic as
real, importable functions instead of a CLI script the college owner had
to run and type into by hand.
"""

import math

from app.database.session import get_cursor
from app.rag.embeddings import get_embedding


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    return dot / (norm_a * norm_b)


def search_courses_semantic(
    query: str,
    top_courses: int = 5,
    chunks_per_course: int = 2,
    raw_pool: int = 30,
    boost_course_names: "set[str] | None" = None,
    boost_amount: float = 0.12,
) -> list[dict]:
    """
    Ranks courses by how well they match the MEANING of `query`, each with
    its best-matching chunks attached. Every course appears at most once,
    ranked by its single best-matching chunk -- not once per matching chunk.

    boost_course_names: when the caller already KNOWS for certain the
    student wants one of these courses (e.g. a real category they clicked,
    not a guess), add boost_amount to its raw cosine score before ranking.
    This is for genuinely known signals only -- courses in a category
    with little real content can otherwise lose to an unrelated course
    that happens to share more literal wording with the rest of the query
    (e.g. a single-course category losing to a multi-course one whose
    courses are literally named after a word in the query).
    """
    query_embedding = get_embedding(query)

    with get_cursor() as cur:
        cur.execute("SELECT course_name, section, chunk_text, embedding FROM course_chunks")
        rows = cur.fetchall()

    boost_course_names = boost_course_names or set()

    scored = sorted(
        (
            (
                _cosine_similarity(query_embedding, row["embedding"])
                + (boost_amount if row["course_name"] in boost_course_names else 0.0),
                row["course_name"],
                row["section"],
                row["chunk_text"],
            )
            for row in rows
        ),
        key=lambda x: -x[0],
    )

    by_course: dict[str, dict] = {}
    for score, course_name, section, chunk_text in scored[:raw_pool]:
        entry = by_course.setdefault(course_name, {"best_score": score, "pieces": []})
        if len(entry["pieces"]) < chunks_per_course:
            entry["pieces"].append({"score": score, "section": section, "text": chunk_text})

    ranked = sorted(by_course.items(), key=lambda item: -item[1]["best_score"])
    return [
        {"course_name": name, "best_score": data["best_score"], "pieces": data["pieces"]}
        for name, data in ranked[:top_courses]
    ]
