"""
Opens and manages the connection to the live PostgreSQL database, using the
credentials from config.py. This is the only file allowed to call
psycopg2.connect() directly -- everything else (repositories, tools, later
the agent) goes through get_cursor() instead.
"""

from contextlib import contextmanager

import psycopg2
import psycopg2.extras

from app.config import settings


@contextmanager
def get_connection():
    conn = psycopg2.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user=settings.db_user,
        password=settings.db_password,
    )
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def get_cursor():
    """
    Yields a cursor whose rows behave like dicts (row["name_en"]) instead of
    plain tuples (row[1]). Commits automatically when the block finishes
    without error; the connection always closes either way.
    """
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            yield cur
            conn.commit()
