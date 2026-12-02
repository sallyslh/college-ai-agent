"""
Admin-only endpoints: live conversation monitoring and human takeover.
Reads/writes the app-owned conversation_sessions/conversation_messages
tables (database/repositories/conversations.py) -- never touches Agno's
own internal session memory, which is a separate, untouched thing purely
for the AI's own context window.
"""

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.database.repositories import conversations as conversations_repo
from app.services.admin_auth import get_current_admin, login as admin_login

router = APIRouter(prefix="/admin")


class LoginRequest(BaseModel):
    password: str


class LoginResponse(BaseModel):
    token: str


@router.post("/login", response_model=LoginResponse)
def login(request: LoginRequest) -> LoginResponse:
    token = admin_login(request.password)
    return LoginResponse(token=token)


class ConversationSummary(BaseModel):
    session_id: str
    student_name: Optional[str]
    mobile_number: Optional[str]
    human_takeover_active: bool
    taken_over_by: Optional[str]
    created_at: datetime
    updated_at: datetime
    last_message_preview: Optional[str]


class ConversationMessageOut(BaseModel):
    id: int
    sender: str
    content: str
    created_at: datetime


class ConversationDetail(BaseModel):
    session_id: str
    student_name: Optional[str]
    mobile_number: Optional[str]
    human_takeover_active: bool
    taken_over_by: Optional[str]
    messages: List[ConversationMessageOut]


def _summary(session) -> ConversationSummary:
    messages = conversations_repo.get_messages(session.session_id)
    preview = messages[-1].content if messages else None
    return ConversationSummary(
        session_id=session.session_id,
        student_name=session.student_name,
        mobile_number=session.mobile_number,
        human_takeover_active=session.human_takeover_active,
        taken_over_by=session.taken_over_by,
        created_at=session.created_at,
        updated_at=session.updated_at,
        last_message_preview=preview[:150] if preview else None,
    )


@router.get("/conversations", response_model=List[ConversationSummary])
def list_conversations(
    limit: int = 50,
    active_only: bool = False,
    _admin=Depends(get_current_admin),
) -> List[ConversationSummary]:
    sessions = conversations_repo.list_recent_sessions(limit=limit, active_only=active_only)
    return [_summary(s) for s in sessions]


@router.get("/conversations/{session_id}", response_model=ConversationDetail)
def get_conversation(session_id: str, _admin=Depends(get_current_admin)) -> ConversationDetail:
    session = conversations_repo.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="No conversation with that session id.")
    messages = conversations_repo.get_messages(session_id)
    return ConversationDetail(
        session_id=session.session_id,
        student_name=session.student_name,
        mobile_number=session.mobile_number,
        human_takeover_active=session.human_takeover_active,
        taken_over_by=session.taken_over_by,
        messages=[
            ConversationMessageOut(id=m.id, sender=m.sender.value, content=m.content, created_at=m.created_at)
            for m in messages
        ],
    )


@router.post("/conversations/{session_id}/takeover", response_model=ConversationSummary)
def takeover_conversation(session_id: str, _admin=Depends(get_current_admin)) -> ConversationSummary:
    session = conversations_repo.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="No conversation with that session id.")
    updated = conversations_repo.set_takeover(session_id, True, taken_over_by="admin")
    return _summary(updated)


@router.post("/conversations/{session_id}/release", response_model=ConversationSummary)
def release_conversation(session_id: str, _admin=Depends(get_current_admin)) -> ConversationSummary:
    session = conversations_repo.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="No conversation with that session id.")
    updated = conversations_repo.set_takeover(session_id, False)
    return _summary(updated)


class ReplyRequest(BaseModel):
    message: str


@router.post("/conversations/{session_id}/reply", response_model=ConversationMessageOut)
def reply_to_conversation(
    session_id: str, request: ReplyRequest, _admin=Depends(get_current_admin)
) -> ConversationMessageOut:
    session = conversations_repo.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="No conversation with that session id.")
    if not session.human_takeover_active:
        raise HTTPException(status_code=400, detail="Take over this conversation before replying.")
    message = conversations_repo.add_message(session_id, "admin", request.message)
    return ConversationMessageOut(
        id=message.id, sender=message.sender.value, content=message.content, created_at=message.created_at
    )
