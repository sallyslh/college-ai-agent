"""
Typed shapes mirroring schema.sql and applications_schema.sql. Not an ORM:
repositories/ build these from plain dict rows returned by session.py's
RealDictCursor.
"""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Optional


class DeliveryMode(str, Enum):
    ON_CAMPUS = "on_campus"
    ONLINE = "online"
    ON_CAMPUS_ONLINE = "on_campus_online"


class CertificateType(str, Enum):
    OFFICIAL_MINISTRY = "official_ministry"
    ACHIEVEMENT = "achievement"


@dataclass(frozen=True)
class Student:
    id: int
    full_name: str
    email: str
    password_hash: str
    created_at: datetime

    @classmethod
    def from_row(cls, row: dict) -> "Student":
        return cls(
            id=row["id"],
            full_name=row["full_name"],
            email=row["email"],
            password_hash=row["password_hash"],
            created_at=row["created_at"],
        )


@dataclass(frozen=True)
class Category:
    id: int
    name_en: str
    name_ar: Optional[str]


@dataclass(frozen=True)
class Branch:
    id: int
    name: str
    region: Optional[str]
    address: Optional[str]
    phone: Optional[str]


@dataclass(frozen=True)
class Course:
    id: int
    category_id: int
    name_en: str
    name_ar: Optional[str]
    hours: int
    price_usd: Decimal
    delivery_mode: DeliveryMode
    certificate_type: CertificateType
    has_verified_content: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime
    eligibility_notes: Optional[str]

    @classmethod
    def from_row(cls, row: dict) -> "Course":
        return cls(
            id=row["id"],
            category_id=row["category_id"],
            name_en=row["name_en"],
            name_ar=row["name_ar"],
            hours=row["hours"],
            price_usd=row["price_usd"],
            delivery_mode=DeliveryMode(row["delivery_mode"]),
            certificate_type=CertificateType(row["certificate_type"]),
            has_verified_content=row["has_verified_content"],
            is_active=row["is_active"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            eligibility_notes=row.get("eligibility_notes"),
        )


@dataclass(frozen=True)
class CoursePrerequisite:
    course_id: int
    prerequisite_id: int


class CourseTiming(str, Enum):
    AM = "AM"
    PM = "PM"


class LeadSource(str, Enum):
    CIS_LEAD = "cis_lead"
    PERSONAL_LEAD = "personal_lead"
    REFERRAL_LEAD = "referral_lead"


class ApplicationStatus(str, Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


class CertificateStamp(str, Enum):
    CIS = "cis"
    STUDENT = "student"


@dataclass(frozen=True)
class Application:
    id: int
    student_id_number: Optional[str]
    student_full_name: str
    mother_full_name: Optional[str]
    nationality: Optional[str]
    place_of_birth: Optional[str]
    birth_record_number: Optional[str]
    place_of_residence: Optional[str]
    date_of_birth: Optional[date]
    mobile_number: str
    email: Optional[str]
    id_document_path: Optional[str]

    course_id: Optional[int]
    course_hours_snapshot: Optional[int]
    course_timing: Optional[CourseTiming]
    course_type: Optional[DeliveryMode]
    instructor_name: Optional[str]
    branch_id: Optional[int]

    lead_source: Optional[LeadSource]
    lead_source_detail: Optional[str]

    course_fees: Optional[Decimal]
    discount_code: Optional[str]
    course_fees_after_discount: Optional[Decimal]

    cis_certificate: bool
    official_certificate: bool
    certificate_stamp: Optional[CertificateStamp]

    remarks: Optional[str]
    status: ApplicationStatus

    student_signature_date: Optional[datetime]
    created_at: datetime
    student_id: Optional[int]  # the logged-in account that submitted this,
    # if any -- NULL for applications submitted before accounts existed

    @classmethod
    def from_row(cls, row: dict) -> "Application":
        return cls(
            id=row["id"],
            student_id_number=row["student_id_number"],
            student_full_name=row["student_full_name"],
            mother_full_name=row["mother_full_name"],
            nationality=row["nationality"],
            place_of_birth=row["place_of_birth"],
            birth_record_number=row["birth_record_number"],
            place_of_residence=row["place_of_residence"],
            date_of_birth=row["date_of_birth"],
            mobile_number=row["mobile_number"],
            email=row["email"],
            id_document_path=row["id_document_path"],
            course_id=row["course_id"],
            course_hours_snapshot=row["course_hours_snapshot"],
            course_timing=CourseTiming(row["course_timing"]) if row["course_timing"] else None,
            course_type=DeliveryMode(row["course_type"]) if row["course_type"] else None,
            instructor_name=row["instructor_name"],
            branch_id=row["branch_id"],
            lead_source=LeadSource(row["lead_source"]) if row["lead_source"] else None,
            lead_source_detail=row["lead_source_detail"],
            course_fees=row["course_fees"],
            discount_code=row["discount_code"],
            course_fees_after_discount=row["course_fees_after_discount"],
            cis_certificate=row["cis_certificate"],
            official_certificate=row["official_certificate"],
            certificate_stamp=CertificateStamp(row["certificate_stamp"]) if row["certificate_stamp"] else None,
            remarks=row["remarks"],
            status=ApplicationStatus(row["status"]),
            student_signature_date=row["student_signature_date"],
            created_at=row["created_at"],
            student_id=row.get("student_id"),
        )


class EscalationStatus(str, Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"


@dataclass(frozen=True)
class Escalation:
    id: int
    reason: str
    student_name: Optional[str]
    mobile_number: Optional[str]
    course_id: Optional[int]
    session_id: Optional[str]
    status: EscalationStatus
    created_at: datetime

    @classmethod
    def from_row(cls, row: dict) -> "Escalation":
        return cls(
            id=row["id"],
            reason=row["reason"],
            student_name=row["student_name"],
            mobile_number=row["mobile_number"],
            course_id=row["course_id"],
            session_id=row["session_id"],
            status=EscalationStatus(row["status"]),
            created_at=row["created_at"],
        )


class MessageSender(str, Enum):
    STUDENT = "student"
    ASSISTANT = "assistant"
    ADMIN = "admin"


@dataclass(frozen=True)
class ConversationSession:
    session_id: str
    student_name: Optional[str]
    mobile_number: Optional[str]
    human_takeover_active: bool
    taken_over_at: Optional[datetime]
    taken_over_by: Optional[str]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_row(cls, row: dict) -> "ConversationSession":
        return cls(
            session_id=row["session_id"],
            student_name=row["student_name"],
            mobile_number=row["mobile_number"],
            human_takeover_active=row["human_takeover_active"],
            taken_over_at=row["taken_over_at"],
            taken_over_by=row["taken_over_by"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )


@dataclass(frozen=True)
class ConversationMessage:
    id: int
    session_id: str
    sender: MessageSender
    content: str
    created_at: datetime

    @classmethod
    def from_row(cls, row: dict) -> "ConversationMessage":
        return cls(
            id=row["id"],
            session_id=row["session_id"],
            sender=MessageSender(row["sender"]),
            content=row["content"],
            created_at=row["created_at"],
        )
