"""
Read-only endpoints for the course catalog and recommendations, used by
the browse/marketing frontend (Explore, course detail, "Find Your Course"
quiz) -- separate from /chat, which is the conversational agent. These
never touch the LLM for course data; they call the same tested
tools/services the agent uses, directly. /recommend is the one exception
that does call an LLM-adjacent path (semantic search embeddings), but not
the conversational agent itself -- no session, no chat history.
"""

from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.database.models import DeliveryMode
from app.database.repositories import branches as branches_repo
from app.services.branch_coordinates import get_branch_coordinates
from app.services.recommendation import recommend_courses
from app.tools import course_tools

router = APIRouter()


class CourseSummary(BaseModel):
    id: int
    name: str
    category: str
    hours: int
    price_usd: float
    delivery_mode: str
    certificate_type: str
    has_verified_content: bool


class OutlineModule(BaseModel):
    section: Optional[str] = None
    text: str


class CourseOutline(BaseModel):
    modules: List[OutlineModule]
    prerequisites: List[str]


class CourseDetail(BaseModel):
    id: int
    name: str
    category: str
    hours: int
    price_usd: float
    delivery_mode: str
    certificate_type: str
    certificate_explanation: Optional[str] = None
    has_verified_content: bool
    eligibility_notes: Optional[str] = None
    outline: Optional[CourseOutline] = None


class BranchSummary(BaseModel):
    id: int
    name: str
    region: Optional[str] = None
    # Approximate town-center coordinates for map display -- see
    # services/branch_coordinates.py's own docstring for why these are
    # approximate, not a verified exact address. None for a branch name
    # that isn't in that lookup yet.
    lat: Optional[float] = None
    lng: Optional[float] = None


class RecommendRequest(BaseModel):
    goal: str
    preferred_delivery_mode: Optional[str] = None
    interests: Optional[List[str]] = None
    student_age: Optional[int] = None
    student_gender: Optional[str] = None


@router.get("/courses", response_model=List[CourseSummary])
def list_courses() -> List[CourseSummary]:
    return course_tools.list_courses()


@router.get("/courses/{course_id}", response_model=CourseDetail)
def get_course(course_id: int) -> CourseDetail:
    detail = course_tools.get_course_detail(course_id)
    if not detail:
        raise HTTPException(status_code=404, detail=f"No course found with id {course_id}.")
    return detail


@router.get("/branches", response_model=List[BranchSummary])
def list_branches() -> List[BranchSummary]:
    result = []
    for b in branches_repo.list_branches():
        coords = get_branch_coordinates(b.name)
        result.append({
            "id": b.id,
            "name": b.name,
            "region": b.region,
            "lat": coords[0] if coords else None,
            "lng": coords[1] if coords else None,
        })
    return result


@router.post("/recommend")
def recommend(request: RecommendRequest) -> dict:
    if (
        request.preferred_delivery_mode
        and request.preferred_delivery_mode not in DeliveryMode._value2member_map_
    ):
        raise HTTPException(
            status_code=400,
            detail="preferred_delivery_mode must be 'on_campus', 'online', or 'on_campus_online'.",
        )
    return recommend_courses(
        goal=request.goal,
        preferred_delivery_mode=request.preferred_delivery_mode,
        interests=request.interests,
        student_age=request.student_age,
        student_gender=request.student_gender,
        top_n=5,
    )
