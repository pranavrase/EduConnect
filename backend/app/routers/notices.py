"""The notice board.

The admin writes to everyone or to a department, a HOD to their own department
and faculty to the classes they teach. Everyone reads only what is meant for them.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import ColumnElement, and_, func, or_, select, true
from sqlalchemy.orm import Session, joinedload

from app.academic import current_academic_year
from app.crud import save
from app.deps import CurrentUser, DbSession, require_roles
from app.models import (
    Course,
    Department,
    Enrollment,
    Faculty,
    Notice,
    Role,
    Semester,
    Student,
    Subject,
    SubjectAssignment,
    User,
)
from app.routers.classes import assignment_query
from app.schemas import Audience, Id, NoticeIn, NoticeOut, NoticePage
from app.timetable import class_name

router = APIRouter(prefix="/notices", tags=["Notices"])

PAGE_SIZE = 20


def visible_to(user: User) -> ColumnElement[bool]:
    """The notices this user may read."""
    if user.role == Role.ADMIN:
        return true()
    if user.role == Role.STUDENT:
        departments = (
            select(Course.department_id)
            .join(Semester, Semester.course_id == Course.id)
            .join(Student, Student.semester_id == Semester.id)
            .where(Student.user_id == user.id)
        )
        classes = (
            select(Enrollment.assignment_id)
            .join(Enrollment.student)
            .where(Student.user_id == user.id)
        )
    else:
        departments = select(Faculty.department_id).where(Faculty.user_id == user.id)
        classes = (
            select(SubjectAssignment.id)
            .join(SubjectAssignment.faculty)
            .where(Faculty.user_id == user.id)
        )
    return or_(
        and_(Notice.department_id.is_(None), Notice.assignment_id.is_(None)),
        Notice.department_id.in_(departments),
        Notice.assignment_id.in_(classes),
        Notice.author_id == user.id,
    )


def allowed_audiences(db: Session, user: User) -> list[Audience]:
    """Whom this user may write to. Creating a notice checks against this list."""
    if user.role == Role.ADMIN:
        departments = db.scalars(select(Department).order_by(Department.name))
        return [
            Audience(label="Everyone"),
            *(Audience(label=d.name, department_id=d.id) for d in departments),
        ]
    audiences = []
    if user.role == Role.HOD:
        own = db.scalar(select(Department).join(Faculty).where(Faculty.user_id == user.id))
        if own:
            audiences.append(Audience(label=own.name, department_id=own.id))
    classes = db.scalars(
        assignment_query()
        .join(SubjectAssignment.faculty)
        .where(
            Faculty.user_id == user.id,
            SubjectAssignment.academic_year == current_academic_year(),
        )
    )
    return audiences + [Audience(label=class_name(c), assignment_id=c.id) for c in classes]


def may_delete(notice: Notice, user: User) -> bool:
    return user.role == Role.ADMIN or notice.author_id == user.id


def notice_out(notice: Notice, user: User) -> NoticeOut:
    if notice.department:
        audience = notice.department.name
    elif notice.assignment:
        audience = class_name(notice.assignment)
    else:
        audience = "Everyone"
    return NoticeOut(
        id=notice.id,
        title=notice.title,
        body=notice.body,
        audience=audience,
        author=notice.author.full_name if notice.author else None,
        created_at=notice.created_at,
        can_delete=may_delete(notice, user),
    )


@router.get("")
def list_notices(
    db: DbSession, user: CurrentUser, page: Annotated[int, Query(ge=1, le=100_000)] = 1
) -> NoticePage:
    """The notices for this user, newest first."""
    query = select(Notice).where(visible_to(user))
    notices = db.scalars(
        query.options(
            joinedload(Notice.author),
            joinedload(Notice.department),
            joinedload(Notice.assignment)
            .joinedload(SubjectAssignment.subject)
            .joinedload(Subject.semester)
            .joinedload(Semester.course),
        )
        .order_by(Notice.created_at.desc(), Notice.id.desc())
        .limit(PAGE_SIZE)
        .offset((page - 1) * PAGE_SIZE)
    )
    return NoticePage(
        items=[notice_out(notice, user) for notice in notices],
        total=db.scalar(select(func.count()).select_from(query.subquery())),
        page_size=PAGE_SIZE,
    )


writers = Depends(require_roles(Role.ADMIN, Role.HOD, Role.FACULTY))


@router.get("/audiences")
def list_audiences(db: DbSession, user: User = writers) -> list[Audience]:
    """Whom the logged-in user may write to."""
    return allowed_audiences(db, user)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_notice(data: NoticeIn, db: DbSession, user: User = writers) -> NoticeOut:
    wanted = (data.department_id, data.assignment_id)
    if wanted not in [(a.department_id, a.assignment_id) for a in allowed_audiences(db, user)]:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "You cannot send a notice to this department or class"
        )
    notice = Notice(**data.model_dump(), author=user)
    db.add(notice)
    save(db)
    return notice_out(notice, user)


@router.delete("/{notice_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_notice(notice_id: Id, db: DbSession, user: CurrentUser) -> None:
    """Delete a notice: its author, or the admin."""
    notice = db.get(Notice, notice_id)
    if notice is None or not may_delete(notice, user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Notice not found")
    db.delete(notice)
    save(db)
