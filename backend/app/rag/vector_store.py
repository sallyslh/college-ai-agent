"""
NOT a separate vector DB -- we deliberately skipped pgvector (unavailable on
local Windows PostgreSQL) and use a plain DOUBLE PRECISION[] column instead,
since 571 chunks is small enough for in-Python cosine similarity to be
instant. See vector_schema_simple.sql. Revisit only if the chunk count grows
into the thousands.
STATUS: this file is really just documentation -- the actual "vector store"
IS the course_chunks table, queried directly in retriever.py.
"""
