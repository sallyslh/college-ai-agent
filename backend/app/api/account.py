"""
Everything behind a login: a student's real applications, their
self-tracked module progress on a real course, and a real "what's next"
suggestion. All routes require get_current_student -- there's no
anonymous access to any of this.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.database.models import Student
from app.database.repositories import courses as courses_repo
from app.database.repositories import progress as progress_repo
from app.services.auth import get_current_student
from app.services.recommendation import recommend_courses
from app.tools import application_tools

router = APIRouter(prefix="/me")


class ApplicationSummaryOut(BaseModel):
    application_id: int
    student_name: str
    mobile_number: str
    course: Optional[str] = None
    course_id: Optional[int] = None
    branch: Optional[str] = None
    course_fees: Optional[float] = None
    course_fees_after_discount: Optional[float] = None
    status: str


class ModuleProgressOut(BaseModel):
    section: str
    text: str
    completed: bool
    completed_at: Optional[str] = None


class ProgressToggleRequest(BaseModel):
    section: str
    completed: bool


class WhatsNextCourse(BaseModel):
    id: int
    name: str
    category: str
    hours: int
    price_usd: float
    delivery_mode: str
    certificate_type: str
    has_verified_content: bool


class WhatsNextResponse(BaseModel):
    source: str  # "prerequisite" or "recommended" -- never a hardcoded pick
    courses: List[WhatsNextCourse]


def _course_summary_by_id(course_id: int) -> Optional[dict]:
    found = courses_repo.get_course_with_category_by_id(course_id)
    if not found:
        return None
    course, category_name = found
    return {
        "id": course.id,
        "name": course.name_en,
        "category": category_name,
        "hours": course.hours,
        "price_usd": float(course.price_usd),
        "delivery_mode": course.delivery_mode.value,
        "certificate_type": course.certificate_type.value,
        "has_verified_content": course.has_verified_content,
    }


@router.get("/applications", response_model=List[ApplicationSummaryOut])
def my_applications(student: Student = Depends(get_current_student)) -> List[dict]:
    return application_tools.list_applications_for_student(student.id)


@router.get("/courses/{course_id}/progress", response_model=List[ModuleProgressOut])
def get_course_progress(course_id: int, student: Student = Depends(get_current_student)) -> List[dict]:
    course = courses_repo.get_course_by_id(course_id)
    if not course:
        raise HTTPException(status_code=404, detail=f"No course found with id {course_id}.")

    modules = courses_repo.get_outline_chunks(course.name_en)
    progress_by_section = {
        row["section"]: row for row in progress_repo.get_progress_rows(student.id, course_id)
    }

    result = []
    for module in modules:
        row = progress_by_section.get(module["section"])
        result.append(
            {
                "section": module["section"],
                "text": module["text"],
                "completed": bool(row["completed"]) if row else False,
                "completed_at": row["completed_at"].isoformat() if row and row["completed_at"] else None,
            }
        )
    return result


@router.post("/courses/{course_id}/progress")
def toggle_course_progress(
    course_id: int,
    request: ProgressToggleRequest,
    student: Student = Depends(get_current_student),
) -> dict:
    course = courses_repo.get_course_by_id(course_id)
    if not course:
        raise HTTPException(status_code=404, detail=f"No course found with id {course_id}.")

    # Only real sections for this course can be ticked -- never an
    # arbitrary string the client happens to send.
    valid_sections = {m["section"] for m in courses_repo.get_outline_chunks(course.name_en)}
    if request.section not in valid_sections:
        raise HTTPException(status_code=400, detail="Not a real module for this course.")

    progress_repo.upsert_progress(student.id, course_id, request.section, request.completed)
    return {"section": request.section, "completed": request.completed}


@router.get("/courses/{course_id}/whats-next", response_model=WhatsNextResponse)
def whats_next(course_id: int, student: Student = Depends(get_current_student)) -> WhatsNextResponse:
    course = courses_repo.get_course_by_id(course_id)
    if not course:
        raise HTTPException(status_code=404, detail=f"No course found with id {course_id}.")

    # This answer never depends on WHICH student is asking -- only the
    # course itself (see data/whats_next_cache_schema.sql) -- so a cache
    # hit here is always as correct as a fresh computation, and skips the
    # 16+ second LLM reasoning pass recommend_courses() runs on every
    # "recommended" fallback below (measured directly, not estimated).
    cached = courses_repo.get_cached_whats_next(course_id)
    if cached:
        source, course_ids = cached
    else:
        # Real curriculum links first (courses that list this one as a
        # prerequisite) -- only fall back to a semantic suggestion when no
        # such real link exists.
        requiring = courses_repo.get_courses_requiring(course_id)
        if requiring:
            source, course_ids = "prerequisite", [c.id for c in requiring]
        else:
            recommendation = recommend_courses(
                goal=f"Already completed {course.name_en}, looking for a good next course.",
                top_n=3,
            )
            source = "recommended"
            course_ids = [c["id"] for c in recommendation.get("candidates", []) if c.get("id") != course_id]
        courses_repo.set_cached_whats_next(course_id, source, course_ids)

    summaries = [s for s in (_course_summary_by_id(cid) for cid in course_ids) if s]
    return WhatsNextResponse(source=source, courses=summaries)
