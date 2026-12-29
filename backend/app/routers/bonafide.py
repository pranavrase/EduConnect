"""Bonafide and attendance certificates: the student applies, the HOD approves, the
receptionist issues.

    pending --approve (HOD)--> approved --issue (receptionist)--> issued
       |                          |
       +-------- reject ----------+-----------------------------> rejected

The admin can look at everything but decides nothing.
"""

from collections.abc import Callable
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import ColumnElement, Select, func, or_, select, true
from sqlalchemy.orm import Session, contains_eager, joinedload

from app.certificates import build_certificate, write_attendance_statement, write_statement
from app.crud import save
from app.deps import CurrentUser, DbSession, require_roles
from app.models import (
    BonafideRequest,
    BonafideStatus,
    CertificateKind,
    Course,
    Faculty,
    Role,
    Semester,
    Student,
    User,
)
from app.pdf import pdf_response
from app.routers.attendance import current_attendance
from app.schemas import (
    BonafideIn,
    BonafideOut,
    BonafidePage,
    Id,
    MySubjectAttendance,
    ReasonIn,
    StudentOut,
)
from app.semesters import Semesters, semester_numbers

router = APIRouter(prefix="/bonafide", tags=["Bonafide certificates"])

PAGE_SIZE = 20
PENDING, APPROVED = BonafideStatus.PENDING, BonafideStatus.APPROVED
ISSUED, REJECTED = BonafideStatus.ISSUED, BonafideStatus.REJECTED

# What each role can do with an application in each status
ACTIONS = {
    (Role.STUDENT, PENDING): ["cancel"],
    (Role.STUDENT, ISSUED): ["download"],
    (Role.HOD, PENDING): ["approve", "reject"],
    (Role.HOD, ISSUED): ["download"],
    (Role.RECEPTIONIST, APPROVED): ["issue", "reject"],
    (Role.RECEPTIONIST, ISSUED): ["download"],
    (Role.ADMIN, ISSUED): ["download"],
}


def visible_to(user: User) -> ColumnElement[bool]:
    """Students see their own applications, HODs those of their department and
    the receptionist those that a HOD has approved."""
    if user.role == Role.ADMIN:
        return true()
    if user.role == Role.RECEPTIONIST:
        return or_(
            BonafideRequest.status.in_([APPROVED, ISSUED]),
            BonafideRequest.approved_by_id.is_not(None),
        )
    if user.role == Role.HOD:
        own = select(Faculty.department_id).where(Faculty.user_id == user.id)
        return Course.department_id.in_(own)
    return Student.user_id == user.id


def request_query(user: User) -> Select[tuple[BonafideRequest]]:
    return (
        select(BonafideRequest)
        .join(BonafideRequest.student)
        .join(Student.semester)
        .join(Semester.course)
        .where(visible_to(user))
        .options(
            contains_eager(BonafideRequest.student).options(
                joinedload(Student.user),
                contains_eager(Student.semester).contains_eager(Semester.course),
            ),
            joinedload(BonafideRequest.approved_by),
            joinedload(BonafideRequest.closed_by),
        )
    )


def request_out(request: BonafideRequest, user: User) -> BonafideOut:
    return BonafideOut(
        id=request.id,
        kind=request.kind,
        number=request.number if request.status == ISSUED else None,
        purpose=request.purpose,
        status=request.status,
        created_at=request.created_at,
        closed_at=request.closed_at,
        reject_reason=request.reject_reason,
        approved_by=request.approved_by.full_name if request.approved_by else None,
        closed_by=request.closed_by.full_name if request.closed_by else None,
        student=StudentOut.model_validate(request.student),
        actions=ACTIONS.get((user.role, request.status), []),
    )


Reader = Annotated[
    User, Depends(require_roles(Role.ADMIN, Role.HOD, Role.STUDENT, Role.RECEPTIONIST))
]


@router.get("")
def list_requests(
    db: DbSession,
    user: Reader,
    choice: Semesters,
    kind: CertificateKind = CertificateKind.BONAFIDE,
    status: BonafideStatus | None = None,
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
) -> BonafidePage:
    """Applications, newest first. The semester is the one the student is in now."""
    query = request_query(user).where(BonafideRequest.kind == kind)
    semesters = semester_numbers(db, query)
    query = query.where(choice.condition)
    if status is not None:
        query = query.where(BonafideRequest.status == status)
    requests = db.scalars(
        query.order_by(BonafideRequest.created_at.desc(), BonafideRequest.id.desc())
        .limit(PAGE_SIZE)
        .offset((page - 1) * PAGE_SIZE)
    )
    return BonafidePage(
        items=[request_out(request, user) for request in requests],
        total=db.scalar(query.options().with_only_columns(func.count(BonafideRequest.id))),
        page_size=PAGE_SIZE,
        semesters=semesters,
    )


def attendance_to_certify(db: Session, student: Student) -> list[MySubjectAttendance]:
    subjects = current_attendance(db, student)
    if not subjects:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "There is no attendance in this semester yet"
        )
    return subjects


@router.post("", status_code=status.HTTP_201_CREATED)
def apply(
    data: BonafideIn, db: DbSession, user: User = Depends(require_roles(Role.STUDENT))
) -> BonafideOut:
    student = db.scalar(select(Student).where(Student.user_id == user.id))
    if student is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Your login has no student record. Ask the college office."
        )
    if data.kind == CertificateKind.ATTENDANCE:
        attendance_to_certify(db, student)
    request = BonafideRequest(student=student, kind=data.kind, purpose=data.purpose)
    db.add(request)
    # The database allows one open application of each kind per student.
    save(db, duplicate="You already have an application that is not finished")
    return request_out(request, user)


def find_request(db: Session, request_id: int, user: User, *, lock: bool = False):
    query = request_query(user).where(BonafideRequest.id == request_id)
    if lock:
        # Two people deciding at once: the second waits and then sees the result.
        query = query.with_for_update(of=BonafideRequest).execution_options(populate_existing=True)
    request = db.scalar(query)
    if request is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    return request


def allowed_request(action: str) -> Callable[..., BonafideRequest]:
    """Dependency: load and lock an application on which the user may do `action`."""

    def load(request_id: Id, db: DbSession, user: Reader) -> BonafideRequest:
        request = find_request(db, request_id, user, lock=True)
        if action not in ACTIONS.get((user.role, request.status), []):
            if not any(role == user.role and action in can for (role, _), can in ACTIONS.items()):
                raise HTTPException(
                    status.HTTP_403_FORBIDDEN, "You do not have permission to do this"
                )
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"This application is already {request.status.value}. Reload the page.",
            )
        return request

    return load


@router.post("/{request_id}/approve")
def approve(
    db: DbSession, user: CurrentUser, request: BonafideRequest = Depends(allowed_request("approve"))
) -> BonafideOut:
    request.status = APPROVED
    request.approved_by = user
    save(db)
    return request_out(request, user)


@router.post("/{request_id}/issue")
def issue(
    db: DbSession, user: CurrentUser, request: BonafideRequest = Depends(allowed_request("issue"))
) -> BonafideOut:
    if request.kind == CertificateKind.ATTENDANCE:
        subjects = attendance_to_certify(db, request.student)
        request.statement = write_attendance_statement(request, subjects)
    else:
        request.statement = write_statement(request)
    request.status = ISSUED
    request.closed_at = datetime.now(timezone.utc)
    request.closed_by = user
    save(db)
    return request_out(request, user)


@router.post("/{request_id}/reject")
def reject(
    data: ReasonIn,
    db: DbSession,
    user: CurrentUser,
    request: BonafideRequest = Depends(allowed_request("reject")),
) -> BonafideOut:
    request.status = REJECTED
    request.reject_reason = data.reason
    request.closed_at = datetime.now(timezone.utc)
    request.closed_by = user
    save(db)
    return request_out(request, user)


@router.delete("/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
def cancel(
    db: DbSession, request: BonafideRequest = Depends(allowed_request("cancel"))
) -> None:
    """A student takes back an application that nobody has decided on."""
    db.delete(request)
    save(db)


@router.get("/{request_id}/certificate")
def download_certificate(request_id: Id, db: DbSession, user: Reader) -> Response:
    request = find_request(db, request_id, user)
    if request.status != ISSUED:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This certificate is not issued")
    return pdf_response(build_certificate(request), f"{request.number}.pdf")
