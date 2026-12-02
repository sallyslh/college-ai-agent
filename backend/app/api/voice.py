"""
Accepts a recorded voice clip from the student and returns the
transcribed text. Deliberately separate from /chat -- this endpoint
knows nothing about courses, sessions, or the agent. The frontend takes
the returned text and sends it through the normal POST /chat flow
exactly like a typed message, so chat.py's tuned behavior never has to
know or care whether a message originated as voice or text.
"""

import tempfile
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile
from pydantic import BaseModel

from app.services.speech_to_text import transcribe

router = APIRouter()


class TranscribeResponse(BaseModel):
    text: str
    language: str


@router.post("/voice/transcribe", response_model=TranscribeResponse)
async def transcribe_voice(file: UploadFile) -> TranscribeResponse:
    if not file.content_type or not file.content_type.startswith("audio/"):
        raise HTTPException(status_code=400, detail="Expected an audio file.")

    suffix = Path(file.filename or "recording.webm").suffix or ".webm"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name

    try:
        text, language = transcribe(tmp_path)
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    if not text:
        raise HTTPException(status_code=422, detail="Couldn't make out any speech in that recording.")

    return TranscribeResponse(text=text, language=language)
