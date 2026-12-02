"""
Raw SQL for conversation_sessions / conversation_messages -- the app's own
transcript record, independent of Agno's internal Postgres session memory.
chat.py writes here on every turn (student and assistant/admin alike);
api/admin.py reads from here for the live conversation list and viewer.
Same get_cursor() pattern as every other repository -- no ORM.
"""

from typing import List, Optional

from app.database.session import get_cursor
from app.database.models import ConversationSession, ConversationMessage


def ensure_session(session_id: str) -> ConversationSession:
    """Creates the row on first contact for this session_id; just touches
    updated_at if it already exists. Called at the top of every /chat turn
    before anything else."""
    with get_cursor() as cur:
        cur.execute(
            """
            INSERT INTO conversation_sessions (session_id)
            VALUES (%s)
            ON CONFLICT (session_id) DO UPDATE SET updated_at = now()
            RETURNING *
            """,
            (session_id,),
        )
        return ConversationSession.from_row(cur.fetchone())


def get_session(session_id: str) -> Optional[ConversationSession]:
    with get_cursor() as cur:
        cur.execute("SELECT * FROM conversation_sessions WHERE session_id = %s", (session_id,))
        row = cur.fetchone()
        return ConversationSession.from_row(row) if row else None


def update_session_identity(session_id: str, student_name: Optional[str], mobile_number: Optional[str]) -> None:
    """Opportunistic -- only overwrites with a real value, never clobbers
    an already-known name/mobile with None."""
    if not student_name and not mobile_number:
        return
    with get_cursor() as cur:
        cur.execute(
            """
            UPDATE conversation_sessions
            SET student_name = COALESCE(%s, student_name),
                mobile_number = COALESCE(%s, mobile_number),
                updated_at = now()
            WHERE session_id = %s
            """,
            (student_name, mobile_number, session_id),
        )


def add_message(session_id: str, sender: str, content: str) -> ConversationMessage:
    with get_cursor() as cur:
        cur.execute(
            """
            INSERT INTO conversation_messages (session_id, sender, content)
            VALUES (%s, %s, %s)
            RETURNING *
            """,
            (session_id, sender, content),
        )
        created = cur.fetchone()
        cur.execute(
            "UPDATE conversation_sessions SET updated_at = now() WHERE session_id = %s",
            (session_id,),
        )
        return ConversationMessage.from_row(created)


def get_messages(session_id: str, after_id: int = 0) -> List[ConversationMessage]:
    with get_cursor() as cur:
        cur.execute(
            "SELECT * FROM conversation_messages WHERE session_id = %s AND id > %s ORDER BY id ASC",
            (session_id, after_id),
        )
        return [ConversationMessage.from_row(row) for row in cur.fetchall()]


def list_recent_sessions(limit: int = 50, active_only: bool = False) -> List[ConversationSession]:
    query = "SELECT * FROM conversation_sessions"
    if active_only:
        query += " WHERE human_takeover_active = TRUE"
    query += " ORDER BY updated_at DESC LIMIT %s"
    with get_cursor() as cur:
        cur.execute(query, (limit,))
        return [ConversationSession.from_row(row) for row in cur.fetchall()]


def set_takeover(session_id: str, active: bool, taken_over_by: Optional[str] = None) -> Optional[ConversationSession]:
    with get_cursor() as cur:
        cur.execute(
            """
            UPDATE conversation_sessions
            SET human_takeover_active = %s,
                taken_over_at = CASE WHEN %s THEN now() ELSE taken_over_at END,
                taken_over_by = CASE WHEN %s THEN %s ELSE taken_over_by END,
                updated_at = now()
            WHERE session_id = %s
            RETURNING *
            """,
            (active, active, active, taken_over_by, session_id),
        )
        row = cur.fetchone()
        return ConversationSession.from_row(row) if row else None
