"""
Student account endpoints: signup, login, logout, and "who am I". Kept
separate from /applications -- an account is a login identity, an
application is one specific course registration; a student can have
several applications tied to one account (see api/account.py).
"""

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, field_validator

from app.database.models import Student
from app.database.repositories import students as students_repo
from app.services.auth import create_session_for, get_current_student, hash_password, verify_password

router = APIRouter(prefix="/auth")


def _validate_email(value: str) -> str:
    if "@" not in value or "." not in value.split("@")[-1]:
        raise ValueError("Enter a valid email address.")
    return value.strip().lower()


class SignupRequest(BaseModel):
    full_name: str
    email: str
    password: str

    _validate_email = field_validator("email")(_validate_email)


class LoginRequest(BaseModel):
    email: str
    password: str

    _validate_email = field_validator("email")(_validate_email)


class StudentOut(BaseModel):
    id: int
    full_name: str
    email: str


class AuthResponse(BaseModel):
    token: str
    student: StudentOut


def _student_out(student: Student) -> StudentOut:
    return StudentOut(id=student.id, full_name=student.full_name, email=student.email)


@router.post("/signup", response_model=AuthResponse)
def signup(request: SignupRequest) -> AuthResponse:
    if len(request.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")
    if students_repo.get_student_by_email(request.email):
        raise HTTPException(status_code=400, detail="An account with this email already exists.")

    student = students_repo.create_student(
        full_name=request.full_name.strip(),
        email=request.email.lower(),
        password_hash=hash_password(request.password),
    )
    token = create_session_for(student)
    return AuthResponse(token=token, student=_student_out(student))


@router.post("/login", response_model=AuthResponse)
def login(request: LoginRequest) -> AuthResponse:
    student = students_repo.get_student_by_email(request.email)
    if not student or not verify_password(request.password, student.password_hash):
        # Same message either way -- doesn't reveal whether the email exists.
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    token = create_session_for(student)
    return AuthResponse(token=token, student=_student_out(student))


@router.post("/logout")
def logout(authorization: str = Header(None)) -> dict:
    if authorization and authorization.startswith("Bearer "):
        students_repo.delete_session(authorization.removeprefix("Bearer ").strip())
    return {"logged_out": True}


@router.get("/me", response_model=StudentOut)
def me(student: Student = Depends(get_current_student)) -> StudentOut:
    return _student_out(student)
