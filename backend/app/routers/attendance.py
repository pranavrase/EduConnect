"""Attendance: teachers take it for their own classes, students see their own.

The admin can also open and correct the attendance of any class.
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from app.academic import current_academic_year
from app.attendance import attendance_stats
from app.config import settings
from app.crud import save
from app.deps import CurrentUser, DbSession, require_roles
from app.leave import enrollments_on_leave, on_leave
from app.models import (
    AttendanceRecord,
    ClassSession,
    Enrollment,
    Role,
    Student,
    SubjectAssignment,
    User,
)
from app.routers.classes import (
    CLASS_NOT_FOUND,
    assignment_out,
    assignment_query,
    can_open,
    get_visible_assignment,
)
from app.schemas import (
    ClassAttendanceOut,
    Id,
    MyAttendanceOut,
    MySessionOut,
    MySubjectAttendance,
    MySubjectDetailOut,
    SessionDetailOut,
    SessionIn,
    SessionOut,
    SessionStudentOut,
    StudentAttendanceOut,
)

router = APIRouter(tags=["Attendance"])
MINIMUM = settings.attendance_minimum

SESSION_DUPLICATE = "Attendance for this date and period has already been taken"
record_count = func.count(AttendanceRecord.id)
attended_count = record_count.filter(AttendanceRecord.present)
leave_count = record_count.filter(on_leave)
# Classes missed on approved leave do not count at all.
held_count = record_count.filter(~on_leave)


# --- Teachers and admin ---


def get_visible_session(session_id: Id, db: DbSession, user: CurrentUser) -> ClassSession:
    session = db.get(ClassSession, session_id)
    if session is None or not can_open(session.assignment, user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Attendance not found")
    return session


def check_date(day: date, academic_year: str) -> None:
    if day > date.today():
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Attendance cannot be taken for a future date"
        )
    # "2026-27" covers dates in 2026 and 2027. This catches a mistyped year.
    if day.year - int(academic_year[:4]) not in (0, 1):
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"This class belongs to the year {academic_year}"
        )


def check_students(data: SessionIn, expected: set[int]) -> None:
    """Every student must be marked exactly once, and nobody from another class."""
    marked = [record.enrollment_id for record in data.records]
    if len(marked) != len(expected) or set(marked) != expected:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "The student list has changed. Reload the page and mark attendance again.",
        )


def session_rows(db: Session, condition: ColumnElement[bool]) -> list[SessionOut]:
    """Sessions with their numbers, newest first"""
    rows = db.execute(
        select(
            ClassSession.id,
            ClassSession.date,
            ClassSession.period,
            attended_count.label("present"),
            leave_count.label("on_leave"),
            record_count.label("total"),
        )
        .join(ClassSession.records)
        .where(condition)
        .group_by(ClassSession.id)
        .order_by(ClassSession.date.desc(), ClassSession.period.desc())
    )
    return [SessionOut(**row._mapping) for row in rows]


@router.get("/assignments/{assignment_id}/attendance")
def class_attendance(
    db: DbSession, assignment: SubjectAssignment = Depends(get_visible_assignment)
) -> ClassAttendanceOut:
    """Return each student's percentage and all sessions, newest first."""
    students = db.execute(
        select(
            Enrollment.id, Student.roll_number, User.full_name, attended_count, held_count
        )
        .join(Enrollment.student)
        .join(Student.user)
        .outerjoin(AttendanceRecord, AttendanceRecord.enrollment_id == Enrollment.id)
        .where(Enrollment.assignment_id == assignment.id)
        .group_by(Enrollment.id, Student.roll_number, User.full_name)
        .order_by(Student.roll_number)
    )
    return ClassAttendanceOut(
        assignment=assignment_out(assignment),
        minimum=MINIMUM,
        students=[
            StudentAttendanceOut(
                enrollment_id=id_,
                roll_number=roll,
                full_name=name,
                stats=attendance_stats(attended, held, MINIMUM),
            )
            for id_, roll, name, attended, held in students
        ],
        sessions=session_rows(db, ClassSession.assignment_id == assignment.id),
    )


@router.get("/assignments/{assignment_id}/on-leave")
def class_on_leave(
    on: Annotated[date, Query()],
    db: DbSession,
    assignment: SubjectAssignment = Depends(get_visible_assignment),
) -> list[int]:
    """The enrollments with approved leave on a day, for taking attendance"""
    return enrollments_on_leave(db, assignment.id, on)


@router.post("/assignments/{assignment_id}/sessions", status_code=status.HTTP_201_CREATED)
def take_attendance(
    data: SessionIn,
    db: DbSession,
    assignment: SubjectAssignment = Depends(get_visible_assignment),
) -> SessionOut:
    check_date(data.date, assignment.academic_year)
    enrolled = db.scalars(
        select(Enrollment.id).where(Enrollment.assignment_id == assignment.id)
    )
    check_students(data, set(enrolled))
    session = ClassSession(
        assignment_id=assignment.id,
        date=data.date,
        period=data.period,
        records=[AttendanceRecord(**record.model_dump()) for record in data.records],
    )
    db.add(session)
    save(db, duplicate=SESSION_DUPLICATE)
    return session_rows(db, ClassSession.id == session.id)[0]


@router.get("/sessions/{session_id}")
def get_session(
    db: DbSession, session: ClassSession = Depends(get_visible_session)
) -> SessionDetailOut:
    rows = db.execute(
        select(
            Enrollment.id, Student.roll_number, User.full_name, AttendanceRecord.present
        )
        .join(AttendanceRecord.enrollment)
        .join(Enrollment.student)
        .join(Student.user)
        .where(AttendanceRecord.session_id == session.id)
        .order_by(Student.roll_number)
    )
    return SessionDetailOut(
        id=session.id,
        date=session.date,
        period=session.period,
        students=[
            SessionStudentOut(enrollment_id=id_, roll_number=roll, full_name=name, present=present)
            for id_, roll, name, present in rows
        ],
    )


@router.put("/sessions/{session_id}")
def correct_attendance(
    data: SessionIn, db: DbSession, session: ClassSession = Depends(get_visible_session)
) -> SessionOut:
    """Correct a session. Its students stay those who were enrolled that day."""
    check_date(data.date, session.assignment.academic_year)
    check_students(data, {record.enrollment_id for record in session.records})
    present = {record.enrollment_id: record.present for record in data.records}
    session.date = data.date
    session.period = data.period
    for record in session.records:
        record.present = present[record.enrollment_id]
    save(db, duplicate=SESSION_DUPLICATE)
    return session_rows(db, ClassSession.id == session.id)[0]


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(db: DbSession, session: ClassSession = Depends(get_visible_session)) -> None:
    db.delete(session)
    save(db)


# --- Students ---

StudentUser = Depends(require_roles(Role.STUDENT))


def my_attendance_rows(db: Session, user: User, assignment_id: int | None = None):
    """The student's own classes with their counts. Never anyone else's."""
    counts = (
        select(
            Enrollment.assignment_id, attended_count.label("attended"), held_count.label("held")
        )
        .join(Enrollment.student)
        .outerjoin(AttendanceRecord, AttendanceRecord.enrollment_id == Enrollment.id)
        .where(Student.user_id == user.id)
        .group_by(Enrollment.id)
        .subquery()
    )
    query = (
        assignment_query()
        .join(counts, counts.c.assignment_id == SubjectAssignment.id)
        .add_columns(counts.c.attended, counts.c.held)
    )
    if assignment_id is not None:
        query = query.where(SubjectAssignment.id == assignment_id)
    return [
        MySubjectAttendance(
            assignment=assignment_out(assignment),
            stats=attendance_stats(attended, held, MINIMUM),
        )
        for assignment, attended, held in db.execute(query)
    ]


def current_attendance(db: Session, student: Student) -> list[MySubjectAttendance]:
    """The subjects of the student's semester this year in which classes were held"""
    return [
        row
        for row in my_attendance_rows(db, student.user)
        if row.stats.held
        and row.assignment.academic_year == current_academic_year()
        and row.assignment.semester_number == student.semester_number
    ]


@router.get("/my/attendance")
def my_attendance(db: DbSession, user: User = StudentUser) -> MyAttendanceOut:
    """The logged-in student's attendance in each subject."""
    return MyAttendanceOut(minimum=MINIMUM, subjects=my_attendance_rows(db, user))


@router.get("/my/attendance/{assignment_id}")
def my_subject_attendance(
    assignment_id: Id, db: DbSession, user: User = StudentUser
) -> MySubjectDetailOut:
    """The logged-in student's attendance in one subject, day by day."""
    rows = my_attendance_rows(db, user, assignment_id)
    if not rows:
        raise HTTPException(status.HTTP_404_NOT_FOUND, CLASS_NOT_FOUND)
    sessions = db.execute(
        select(
            ClassSession.id,
            ClassSession.date,
            ClassSession.period,
            AttendanceRecord.present,
            on_leave.label("on_leave"),
        )
        .join(AttendanceRecord.session)
        .join(AttendanceRecord.enrollment)
        .join(Enrollment.student)
        .where(Student.user_id == user.id, Enrollment.assignment_id == assignment_id)
        .order_by(ClassSession.date.desc(), ClassSession.period.desc())
    )
    return MySubjectDetailOut(
        assignment=rows[0].assignment,
        stats=rows[0].stats,
        minimum=MINIMUM,
        sessions=[MySessionOut(**row._mapping) for row in sessions],
    )
