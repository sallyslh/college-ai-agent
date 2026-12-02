"""
FastAPI entry point. Wires together api/ -- /chat (the agent) and
/applications (the registration form's direct submit endpoint). Run with:
    uvicorn app.main:app --reload
from the backend/ folder.
"""

import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Windows' console defaults stdout/stderr to the system codepage (cp1252),
# not UTF-8 -- any print() of Arabic (or other non-Latin-1) text crashes
# with UnicodeEncodeError instead of printing. Real bug found via manual
# testing: this took down /voice/transcribe entirely for Arabic input the
# moment a diagnostic print was added in speech_to_text.py -- a 500 on
# every Arabic voice message, strictly worse than not logging at all.
# Fixed once, here, at the real root cause (the stream's encoding) rather
# than avoiding non-ASCII in every print/log call app-wide forever.
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")
if sys.stderr.encoding != "utf-8":
    sys.stderr.reconfigure(encoding="utf-8")

from app.api.chat import router as chat_router
from app.api.admissions import router as admissions_router
from app.api.courses import router as courses_router
from app.api.auth import router as auth_router
from app.api.account import router as account_router
from app.api.admin import router as admin_router
from app.api.voice import router as voice_router

app = FastAPI(title="CIS College AI Agent")

# The React dev server runs on a different port, so the browser blocks
# requests to the API unless it's explicitly allowed. Loose during local
# development -- tighten to the real frontend domain before deploying.
#
# allow_origin_regex additionally covers ngrok's tunnel domains -- for
# temporarily sharing the local dev server publicly (see the ngrok setup
# in project notes). Free ngrok assigns a new random subdomain every time
# a tunnel restarts, so hardcoding one exact URL here would break on the
# next restart; matching the whole domain pattern instead means it keeps
# working without editing this file again each time.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_origin_regex=r"https://.*\.ngrok-free\.(dev|app)|https://.*\.ngrok\.io",
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router)
app.include_router(admissions_router)
app.include_router(courses_router)
app.include_router(auth_router)
app.include_router(account_router)
app.include_router(admin_router)
app.include_router(voice_router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
