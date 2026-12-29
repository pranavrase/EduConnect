"""Leave applications: the student applies and the HOD decides.

    pending --approve--> approved --reject (taking it back)--> rejected
       +------------------- reject ----------------------------> rejected

Classes missed on approved leave do not count in the attendance, see app/leave.py.
The admin can look at everything but decides nothing.
"""

from datetime import date, datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import ColumnElement, Select, func, select, true
from sqlalchemy.orm import Session, contains_eager, joinedload, undefer

from app.crud import save
from app.deps import DbSession, require_roles
from app.models import Course, Faculty, LeaveRequest, RequestStatus, Role, Semester, Student, User
from app.pdf import pdf_response, read_pdf
from app.schemas import Id, LeaveOut, LeavePage, Reason, ReasonIn, StudentOut
from app.semesters import Semesters, semester_numbers

router = APIRouter(prefix="/leave", tags=["Leave"])

PAGE_SIZE = 20
MAX_DAYS = 30  # of one leave
DAYS_BACK = 30  # illness is often reported afterwards
DAYS_AHEAD = 90
PENDING, APPROVED, REJECTED = (
    RequestStatus.PENDING, RequestStatus.APPROVED, RequestStatus.REJECTED,
)

# What each role can do with an application in each status
ACTIONS = {
    (Role.STUDENT, PENDING): ["cancel"],
    (Role.HOD, PENDING): ["approve", "reject"],
    (Role.HOD, APPROVED): ["reject"],
}
Reader = Annotated[User, Depends(require_roles(Role.ADMIN, Role.HOD, Role.STUDENT))]


def visible_to(user: User) -> ColumnElement[bool]:
    if user.role == Role.ADMIN:
        return true()
    if user.role == Role.HOD:
        own = select(Faculty.department_id).where(Faculty.user_id == user.id)
        return Course.department_id.in_(own)
    return Student.user_id == user.id


def leave_query(user: User) -> Select[tuple[LeaveRequest]]:
    return (
        select(LeaveRequest)
        .join(LeaveRequest.student)
        .join(Student.semester)
        .join(Semester.course)
        .where(visible_to(user))
        .options(
            contains_eager(LeaveRequest.student).options(
                joinedload(Student.user),
                contains_eager(Student.semester).contains_eager(Semester.course),
            ),
            joinedload(LeaveRequest.decided_by),
        )
    )


def leave_out(leave: LeaveRequest, user: User) -> LeaveOut:
    return LeaveOut(
        id=leave.id,
        starts_on=leave.starts_on,
        ends_on=leave.ends_on,
        reason=leave.reason,
        has_file=leave.size is not None,
        status=leave.status,
        reject_reason=leave.reject_reason,
        created_at=leave.created_at,
        decided_by=leave.decided_by.full_name if leave.decided_by else None,
        student=StudentOut.model_validate(leave.student),
        actions=ACTIONS.get((user.role, leave.status), []),
    )


@router.get("")
def list_leave(
    db: DbSession,
    user: Reader,
    choice: Semesters,
    status: RequestStatus | None = None,
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
) -> LeavePage:
    """Applications, newest first. The semester is the one the student is in now."""
    query = leave_query(user)
    semesters = semester_numbers(db, query)
    query = query.where(choice.condition)
    if status is not None:
        query = query.where(LeaveRequest.status == status)
    items = db.scalars(
        query.order_by(LeaveRequest.id.desc()).limit(PAGE_SIZE).offset((page - 1) * PAGE_SIZE)
    )
    return LeavePage(
        items=[leave_out(leave, user) for leave in items],
        total=db.scalar(query.options().with_only_columns(func.count(LeaveRequest.id))),
        page_size=PAGE_SIZE,
        semesters=semesters,
    )


def refuse(message: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, message)


def check_dates(starts_on: date, ends_on: date) -> None:
    today = date.today()
    if ends_on < starts_on:
        raise refuse("The last day must not be before the first day")
    if (ends_on - starts_on).days >= MAX_DAYS:
        raise refuse(f"One application can be for at most {MAX_DAYS} days")
    if starts_on < today - timedelta(days=DAYS_BACK):
        raise refuse(f"Leave can start at most {DAYS_BACK} days ago")
    if starts_on > today + timedelta(days=DAYS_AHEAD):
        raise refuse(f"Leave can start at most {DAYS_AHEAD} days from now")


@router.post("", status_code=status.HTTP_201_CREATED)
def apply(
    db: DbSession,
    starts_on: Annotated[date, Form()],
    ends_on: Annotated[date, Form()],
    reason: Annotated[Reason, Form()],
    file: UploadFile | None = None,
    user: User = Depends(require_roles(Role.STUDENT)),
) -> LeaveOut:
    """Apply for leave, with a PDF such as a medical certificate if there is one."""
    check_dates(starts_on, ends_on)
    content = read_pdf(file) if file else None
    # The lock makes a second application wait, so that two cannot overlap.
    student = db.scalar(select(Student).where(Student.user_id == user.id).with_for_update())
    if student is None:
        raise refuse("Your login has no student record. Ask the college office.")
    overlap = select(LeaveRequest.id).where(
        LeaveRequest.student_id == student.id,
        LeaveRequest.status != REJECTED,
        LeaveRequest.starts_on <= ends_on,
        LeaveRequest.ends_on >= starts_on,
    )
    if db.scalar(overlap.limit(1)):
        raise refuse("You already have an application for some of these days")
    leave = LeaveRequest(
        student=student,
        starts_on=starts_on,
        ends_on=ends_on,
        reason=reason,
        size=len(content) if content else None,
        content=content,
    )
    db.add(leave)
    save(db)
    return leave_out(leave, user)


def find_leave(db: Session, leave_id: int, user: User, *options, lock: bool = False):
    query = leave_query(user).where(LeaveRequest.id == leave_id).options(*options)
    if lock:
        # Two people deciding at once: the second waits and then sees the result.
        query = query.with_for_update(of=LeaveRequest).execution_options(populate_existing=True)
    leave = db.scalar(query)
    if leave is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    return leave


def allowed_leave(db: Session, leave_id: int, user: User, action: str) -> LeaveRequest:
    """Load and lock an application on which the user may do `action`."""
    leave = find_leave(db, leave_id, user, lock=True)
    if action not in ACTIONS.get((user.role, leave.status), []):
        raise refuse(f"This application is already {leave.status.value}. Reload the page.")
    return leave


Hod = Annotated[User, Depends(require_roles(Role.HOD))]


def decide(db: Session, leave: LeaveRequest, user: User, result: RequestStatus) -> LeaveOut:
    leave.status = result
    leave.decided_at = datetime.now(timezone.utc)
    leave.decided_by = user
    save(db)
    return leave_out(leave, user)


@router.post("/{leave_id}/approve")
def approve(leave_id: Id, db: DbSession, user: Hod) -> LeaveOut:
    return decide(db, allowed_leave(db, leave_id, user, "approve"), user, APPROVED)


@router.post("/{leave_id}/reject")
def reject(leave_id: Id, data: ReasonIn, db: DbSession, user: Hod) -> LeaveOut:
    """Reject an application, or take back an approval."""
    leave = allowed_leave(db, leave_id, user, "reject")
    leave.reject_reason = data.reason
    return decide(db, leave, user, REJECTED)


@router.delete("/{leave_id}", status_code=status.HTTP_204_NO_CONTENT)
def cancel(leave_id: Id, db: DbSession, user: User = Depends(require_roles(Role.STUDENT))) -> None:
    """A student takes back an application that the HOD has not decided on."""
    db.delete(allowed_leave(db, leave_id, user, "cancel"))
    save(db)


@router.get("/{leave_id}/file")
def download_file(leave_id: Id, db: DbSession, user: Reader) -> Response:
    """Teachers cannot open it, because it can be a medical document."""
    leave = find_leave(db, leave_id, user, undefer(LeaveRequest.content))
    if leave.content is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This application has no file")
    return pdf_response(leave.content, f"leave-{leave.id}.pdf")
