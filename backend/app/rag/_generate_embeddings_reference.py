"""
Generates embeddings for all course content chunks and loads them into Supabase.

BEFORE RUNNING THIS:
1. pip install openai psycopg2-binary  (if you haven't already)
2. Fill in the four values below (marked "FILL IN")
3. Make sure rag_chunks.json is in the same folder as this script
4. Make sure you've already run schema.sql, seed_data.sql,
   prerequisites_and_eligibility.sql, and vector_schema_simple.sql in pgAdmin
   (your own local PostgreSQL -- no Supabase, no pgvector needed)
"""

import json
import time
from openai import OpenAI
import psycopg2

# ============================================================
# FILL IN THESE VALUES
# ============================================================
OPENAI_API_KEY = "sk-..."           # from platform.openai.com/api-keys

# Your local PostgreSQL connection details (same ones pgAdmin uses)
DB_HOST = "localhost"
DB_PASSWORD = "your-postgres-password"   # the one you use to log into pgAdmin
DB_NAME = "cis_college"
DB_USER = "postgres"
# ============================================================

client = OpenAI(api_key=OPENAI_API_KEY)

conn = psycopg2.connect(
    host=DB_HOST,
    port=5432,
    dbname=DB_NAME,
    user=DB_USER,
    password=DB_PASSWORD,
)
cur = conn.cursor()

# Load the 567 chunks
with open("rag_chunks.json", encoding="utf-8") as f:
    chunks = json.load(f)

print(f"Loaded {len(chunks)} chunks. Starting...")

success = 0
skipped = 0

for i, chunk in enumerate(chunks, 1):
    # Look up the real course_id from the courses table by name
    cur.execute("SELECT id FROM courses WHERE name_en = %s", (chunk["course_name"],))
    row = cur.fetchone()
    if row is None:
        print(f"  [{i}] Skipping '{chunk['course_name']}' -- not found in courses table")
        skipped += 1
        continue
    course_id = row[0]

    # Ask OpenAI for the embedding
    try:
        response = client.embeddings.create(
            model="text-embedding-3-small",
            input=chunk["text"],
        )
        embedding = response.data[0].embedding
    except Exception as e:
        print(f"  [{i}] OpenAI error on {chunk['chunk_id']}: {e}")
        time.sleep(2)
        continue

    # Save into Supabase
    cur.execute(
        """
        INSERT INTO course_chunks (chunk_id, course_id, course_name, category, source_type, section, chunk_text, embedding)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (chunk_id) DO NOTHING
        """,
        (chunk["chunk_id"], course_id, chunk["course_name"], chunk["category"],
         chunk["source_type"], chunk["section"], chunk["text"], embedding),
    )
    conn.commit()
    success += 1

    if i % 25 == 0 or i == len(chunks):
        print(f"  {i} / {len(chunks)} done...")

print(f"\nFinished. {success} chunks saved, {skipped} skipped.")
cur.close()
conn.close()
