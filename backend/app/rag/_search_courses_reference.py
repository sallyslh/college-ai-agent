"""
Searches course_chunks by MEANING (not exact words) using the embeddings
we generated earlier. Ask it a question, it returns the most relevant
real course content.

BEFORE RUNNING: fill in the same 4 values as generate_embeddings.py below.
"""

import math
from openai import OpenAI
import psycopg2

# ============================================================
# FILL IN THESE VALUES (same as generate_embeddings.py)
# ============================================================
OPENAI_API_KEY = "sk-..."
DB_HOST = "localhost"
DB_PASSWORD = "your-postgres-password"
DB_NAME = "cis_college"
DB_USER = "postgres"
# ============================================================

client = OpenAI(api_key=OPENAI_API_KEY)
conn = psycopg2.connect(host=DB_HOST, port=5432, dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD)
cur = conn.cursor()


def cosine_similarity(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    return dot / (norm_a * norm_b)


def search(question, top_courses=5, chunks_per_course=2, raw_pool=30):
    # Turn the question into an embedding, the same way we did for the chunks
    response = client.embeddings.create(model="text-embedding-3-small", input=question)
    query_embedding = response.data[0].embedding

    # Pull every stored chunk and compare -- fine at our scale (571 chunks)
    cur.execute("SELECT course_name, section, chunk_text, embedding FROM course_chunks")
    rows = cur.fetchall()

    scored = []
    for course_name, section, chunk_text, embedding in rows:
        score = cosine_similarity(query_embedding, embedding)
        scored.append((score, course_name, section, chunk_text))
    scored.sort(key=lambda x: -x[0])

    # Look at a wider pool of raw chunks, then GROUP them by course so the
    # same course never appears twice in the results -- each course shows
    # its best matching pieces together, ranked by its single best score.
    top_raw = scored[:raw_pool]
    by_course = {}
    for score, course_name, section, chunk_text in top_raw:
        by_course.setdefault(course_name, {"best_score": score, "pieces": []})
        if len(by_course[course_name]["pieces"]) < chunks_per_course:
            by_course[course_name]["pieces"].append((score, section, chunk_text))

    ranked = sorted(by_course.items(), key=lambda x: -x[1]["best_score"])
    return ranked[:top_courses]


if __name__ == "__main__":
    question = input("Ask a question about a course: ")
    results = search(question)

    print(f"\nTop {len(results)} courses:\n")
    for course_name, data in results:
        print(f"=== {course_name} (best match {data['best_score']:.3f}) ===")
        for score, section, chunk_text in data["pieces"]:
            print(f"  [{score:.3f}] {section}: {chunk_text[:200]}...")
        print()
