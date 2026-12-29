"""Account requests: students ask for a login account and the admin decides.

A new student registers for semester 1. A student of a later semester contacts the
admin with their roll number. Nobody can log in before the admin has approved.
The forms are the only pages, besides the login, that work without an account.
"""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, contains_eager

from app import mail
from app.config import settings
from app.crud import get_or_404, save
from app.deps import DbSession, require_roles
from app.models import AccountRequest, Course, RequestStatus, Role, Semester, Student, User
from app.routers.people import STUDENT_DUPLICATE, find_semester
from app.schemas import (
    AccountApproval,
    AccountRequestOut,
    AccountRequestPage,
    ExistingStudentRequest,
    Id,
    NewStudentRequest,
    ReasonIn,
    RegistrationCourse,
)
from app.security import hash_password
from app.semesters import Semesters, semester_numbers

router = APIRouter(tags=["Registration"])
admin_only = Depends(require_roles(Role.ADMIN))

PAGE_SIZE = 20
# The forms are open to everyone, so stop somebody from filling the database.
MAX_PENDING = 500
REQUEST_DUPLICATE = (
    "This email or mobile number is already used. If you have an account, log in or use "
    "Forgot password. If you have already sent a request, wait for the college office."
)


# --- The public forms ---


@router.get("/registration/courses")
def registration_courses(db: DbSession) -> list[RegistrationCourse]:
    """The courses to choose from, without a login"""
    courses = db.scalars(select(Course).join(Course.department).order_by(Course.name)).all()
    return [RegistrationCourse.model_validate(course) for course in courses]


def add_request(
    db: Session, data: NewStudentRequest | ExistingStudentRequest, **details: str | None
) -> None:
    """Save a request, if no account and no waiting request has the email or mobile number.

    The message does not say which of them is used, or by whom.
    """
    semester = find_semester(db, data)
    pending = select(func.count(AccountRequest.id)).where(
        AccountRequest.status == RequestStatus.PENDING
    )
    if db.scalar(pending) >= MAX_PENDING:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "The college office has too many open requests. Please try again later.",
        )
    used = or_(User.email == data.email, User.mobile == data.mobile)
    if db.scalar(select(User.id).where(used).limit(1)):
        raise HTTPException(status.HTTP_409_CONFLICT, REQUEST_DUPLICATE)
    db.add(
        AccountRequest(
            full_name=f"{data.first_name} {data.last_name}",
            email=data.email,
            mobile=data.mobile,
            semester_id=semester.id,
            hashed_password=hash_password(data.password),
            **details,
        )
    )
    save(db, duplicate=REQUEST_DUPLICATE)


@router.post("/registration", status_code=status.HTTP_202_ACCEPTED)
def register(data: NewStudentRequest, db: DbSession) -> None:
    """A new student registers. This is only possible for semester 1."""
    add_request(db, data)


@router.post("/registration/existing", status_code=status.HTTP_202_ACCEPTED)
def contact_admin(data: ExistingStudentRequest, db: DbSession) -> None:
    """A student of a later semester asks the admin for an account."""
    add_request(db, data, roll_number=data.roll_number, message=data.message or None)


# --- For the admin ---


@router.get("/account-requests", dependencies=[admin_only])
def list_requests(
    db: DbSession,
    choice: Semesters,
    status: RequestStatus | None = None,
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
) -> AccountRequestPage:
    """The oldest first while they wait, otherwise the newest first"""
    query = select(AccountRequest).join(AccountRequest.semester)
    semesters = semester_numbers(db, query)
    query = query.where(choice.condition)
    if status is not None:
        query = query.where(AccountRequest.status == status)
    order = AccountRequest.id if status == RequestStatus.PENDING else AccountRequest.id.desc()
    items = db.scalars(
        query.options(contains_eager(AccountRequest.semester).joinedload(Semester.course))
        .order_by(order)
        .limit(PAGE_SIZE)
        .offset((page - 1) * PAGE_SIZE)
    ).all()
    # Possible when the admin made an account after the request had arrived.
    users = db.execute(
        select(User.email, User.mobile).where(
            or_(
                User.email.in_([item.email for item in items]),
                User.mobile.in_([item.mobile for item in items]),
            )
        )
    ).all()
    used = {value for user in users for value in user}
    return AccountRequestPage(
        items=[
            AccountRequestOut.model_validate(item).model_copy(
                update={
                    "already_used": item.status == RequestStatus.PENDING
                    and not used.isdisjoint({item.email, item.mobile})
                }
            )
            for item in items
        ],
        total=db.scalar(select(func.count()).select_from(query.subquery())),
        page_size=PAGE_SIZE,
        semesters=semesters,
    )


def lock_pending(db: Session, request_id: int) -> AccountRequest:
    """The lock makes a second click wait, and then see that it is decided."""
    request = db.scalar(
        select(AccountRequest).where(AccountRequest.id == request_id).with_for_update()
    )
    if request is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Request not found")
    if request.status != RequestStatus.PENDING:
        raise HTTPException(status.HTTP_409_CONFLICT, f"This request is already {request.status.value}")
    return request


def send_decision(tasks: BackgroundTasks, request: AccountRequest, text: str) -> None:
    if mail.is_ready():
        tasks.add_task(
            mail.send_in_background,
            request.email,
            "Your EduConnect account",
            f"Hello {request.full_name},\n\n{text}\n",
        )


@router.post(
    "/account-requests/{request_id}/approve",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[admin_only],
)
def approve_request(
    request_id: Id, data: AccountApproval, tasks: BackgroundTasks, db: DbSession
) -> None:
    """Create the student with the password they chose."""
    request = lock_pending(db, request_id)
    db.add(
        Student(
            user=User(
                full_name=request.full_name,
                email=request.email,
                mobile=request.mobile,
                role=Role.STUDENT,
                hashed_password=request.hashed_password,
            ),
            semester=request.semester,
            section=data.section,
            roll_number=data.roll_number,
        )
    )
    request.status = RequestStatus.APPROVED
    request.hashed_password = None  # it is in the account now
    save(db, duplicate=STUDENT_DUPLICATE)
    send_decision(
        tasks,
        request,
        f"Your account is ready. Your roll number is {data.roll_number}. Log in with it, or "
        f"with this email address, and the password you chose:\n\n"
        f"{settings.frontend_url.rstrip('/')}/login",
    )


@router.post(
    "/account-requests/{request_id}/reject",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[admin_only],
)
def reject_request(request_id: Id, data: ReasonIn, tasks: BackgroundTasks, db: DbSession) -> None:
    request = lock_pending(db, request_id)
    request.status = RequestStatus.REJECTED
    request.reject_reason = data.reason
    request.hashed_password = None
    db.commit()
    send_decision(
        tasks, request, f"The college office did not approve your request. Reason: {data.reason}"
    )


@router.delete(
    "/account-requests/{request_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[admin_only],
)
def delete_request(request_id: Id, db: DbSession) -> None:
    """Remove a decided request with its contact details. An account stays."""
    request = get_or_404(db, AccountRequest, request_id)
    if request.status == RequestStatus.PENDING:
        raise HTTPException(status.HTTP_409_CONFLICT, "Approve or reject this request first")
    db.delete(request)
    db.commit()
