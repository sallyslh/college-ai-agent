"""
Endpoints for the applications table. Right now: the registration form's
submit endpoint -- called directly by the frontend form, bypassing the
agent entirely. That's the whole point of the form existing: real named
fields going straight to the real, tested create_application function,
instead of the AI guessing at a shape.

submit_application requires a logged-in student (see services/auth.py) --
this is the *frontend's* registration path only. The chat agent's own
application_tools.create_application call is a direct Python tool call,
never routed through here, so its behavior (including the "collect
details in chat instead of the form" exception) is unaffected by this.
"""

import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel

from app.database.models import Student
from app.database.repositories import applications as applications_repo
from app.services.auth import get_current_student
from app.tools import application_tools

router = APIRouter()

# Real ID/passport photos, kept server-side only -- never served back over
# HTTP, never git-committed (see .gitignore). id_document_path is
# deliberately NOT a create_application/update_application parameter, so
# the agent can never set it -- only this upload endpoint can.
_UPLOAD_DIR = Path(__file__).resolve().parent.parent.parent / "uploads" / "id_documents"
_ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp", "application/pdf"}
_ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
_MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


class ApplicationRequest(BaseModel):
    student_full_name: str
    mobile_number: str
    course_name: str
    mother_full_name: Optional[str] = None
    nationality: Optional[str] = None
    place_of_birth: Optional[str] = None
    birth_record_number: Optional[str] = None
    place_of_residence: Optional[str] = None
    date_of_birth: Optional[str] = None
    email: Optional[str] = None
    branch_name: Optional[str] = None
    course_timing: Optional[str] = None
    course_type: Optional[str] = None
    discount_code: Optional[str] = None
    lead_source: Optional[str] = None
    lead_source_detail: Optional[str] = None
    remarks: Optional[str] = None


@router.post("/applications")
def submit_application(
    request: ApplicationRequest,
    student: Student = Depends(get_current_student),
) -> dict:
    result = application_tools.create_application(**request.model_dump(), student_id=student.id)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.post("/applications/{application_id}/id-document")
async def upload_id_document(application_id: int, file: UploadFile = File(...)) -> dict:
    if not applications_repo.get_application_by_id(application_id):
        raise HTTPException(status_code=404, detail=f"No application found with id {application_id}.")

    extension = Path(file.filename or "").suffix.lower()
    if file.content_type not in _ALLOWED_CONTENT_TYPES or extension not in _ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="ID/passport photo must be a JPEG, PNG, WEBP, or PDF file.",
        )

    contents = await file.read()
    if len(contents) > _MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="File is too large (10 MB max).")

    _UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    # Never trust the uploaded filename -- a fresh random name avoids both
    # path traversal and collisions between students.
    stored_name = f"{application_id}_{uuid.uuid4().hex}{extension}"
    stored_path = _UPLOAD_DIR / stored_name
    stored_path.write_bytes(contents)

    updated = applications_repo.update_application(application_id, {"id_document_path": str(stored_path)})
    return {"application_id": updated.id, "id_document_received": True}
