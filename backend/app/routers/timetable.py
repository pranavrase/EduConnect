"""The weekly timetable of the current academic year.

The admin fills it in, one section at a time. HODs can look at every section of
their department. Teachers and students see their own classes.
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import ColumnElement, select, true
from sqlalchemy.orm import Session, contains_eager

from app.academic import current_academic_year
from app.config import settings
from app.crud import get_or_404, save
from app.deps import DbSession, require_roles
from app.leave import on_leave
from app.models import (
    AttendanceRecord,
    ClassSession,
    Course,
    Department,
    Enrollment,
    Faculty,
    Role,
    Semester,
    Student,
    SubjectAssignment,
    TimetableSlot,
    User,
)
from app.routers.classes import assignment_out, assignment_query
from app.schemas import (
    DaySlotOut,
    Id,
    PeriodOut,
    PlannedSemesterOut,
    Section,
    SectionTimetableOut,
    SlotIn,
    SlotOut,
    TimetableOut,
)
from app.timetable import check_slot, lock_timetable

router = APIRouter(prefix="/timetable", tags=["Timetable"])
admin_only = Depends(require_roles(Role.ADMIN))
Planner = Annotated[User, Depends(require_roles(Role.ADMIN, Role.HOD))]
Member = Annotated[User, Depends(require_roles(Role.HOD, Role.FACULTY, Role.STUDENT))]


def periods() -> list[PeriodOut]:
    return [
        PeriodOut(number=number, starts=time[:5], ends=time[6:])
        for number, time in enumerate(settings.period_times, start=1)
    ]


def slots(db: Session, *conditions: ColumnElement[bool]) -> list[SlotOut]:
    """This year's slots in order of time."""
    rows = db.execute(
        assignment_query()
        .join(TimetableSlot, TimetableSlot.assignment_id == SubjectAssignment.id)
        .join(SubjectAssignment.faculty)
        .where(SubjectAssignment.academic_year == current_academic_year(), *conditions)
        .add_columns(TimetableSlot)
        .order_by(None)
        .order_by(TimetableSlot.weekday, TimetableSlot.period, TimetableSlot.id)
    )
    return [slot_out(slot, assignment) for assignment, slot in rows]


def slot_out(slot: TimetableSlot, assignment: SubjectAssignment) -> SlotOut:
    return SlotOut(
        id=slot.id,
        weekday=slot.weekday,
        period=slot.period,
        room=slot.room,
        assignment=assignment_out(assignment),
    )


def own_classes(user: User) -> ColumnElement[bool]:
    """The classes a student is enrolled in, or those a teacher teaches."""
    if user.role == Role.STUDENT:
        enrolled = (
            select(Enrollment.assignment_id)
            .join(Enrollment.student)
            .where(Student.user_id == user.id)
        )
        return SubjectAssignment.id.in_(enrolled)
    return Faculty.user_id == user.id


# --- My timetable ---


@router.get("/my")
def my_timetable(db: DbSession, user: Member) -> TimetableOut:
    return TimetableOut(periods=periods(), slots=slots(db, own_classes(user)))


@router.get("/day")
def my_day(on: Annotated[date, Query()], db: DbSession, user: Member) -> list[DaySlotOut]:
    """The user's classes on one date, and whether attendance has been taken.

    The browser sends the date, because the server may be in another time zone.
    """
    day = slots(db, own_classes(user), TimetableSlot.weekday == on.isoweekday())
    held = select(ClassSession.assignment_id, ClassSession.period).where(
        ClassSession.date == on,
        ClassSession.assignment_id.in_([slot.assignment.id for slot in day]),
    )
    if user.role == Role.STUDENT:
        fields = ("present", "on_leave")
        held = (
            held.join(ClassSession.records)
            .join(AttendanceRecord.enrollment)
            .join(Enrollment.student)
            .where(Student.user_id == user.id)
            .add_columns(AttendanceRecord.present, on_leave)
        )
    else:
        fields = ("session_id",)
        held = held.add_columns(ClassSession.id)
    attendance = {
        (class_id, period): dict(zip(fields, values, strict=True))
        for class_id, period, *values in db.execute(held)
    }
    times = {period.number: period for period in periods()}
    return [
        DaySlotOut(
            **slot.model_dump(),
            starts=times[slot.period].starts if slot.period in times else None,
            ends=times[slot.period].ends if slot.period in times else None,
            **attendance.get((slot.assignment.id, slot.period), {}),
        )
        for slot in day
    ]


# --- One section ---


def visible_courses(user: User) -> ColumnElement[bool]:
    """Every course for the admin, those of the department for a HOD"""
    if user.role == Role.HOD:
        return Course.department_id.in_(
            select(Faculty.department_id).where(Faculty.user_id == user.id)
        )
    return true()


def visible_classes(db: Session, user: User) -> list[SubjectAssignment]:
    """This year's classes in the courses that the user may see"""
    return db.scalars(
        assignment_query().where(
            SubjectAssignment.academic_year == current_academic_year(), visible_courses(user)
        )
    ).all()


@router.get("/semesters")
def list_semesters(db: DbSession, user: Planner) -> list[PlannedSemesterOut]:
    """Every semester that the user may look at, also those without classes yet."""
    sections: dict[int, set[str]] = {}
    for a in visible_classes(db, user):
        sections.setdefault(a.subject.semester_id, set()).add(a.section)
    semesters = db.scalars(
        select(Semester)
        .join(Semester.course)
        .join(Course.department)
        .options(contains_eager(Semester.course).contains_eager(Course.department))
        .where(visible_courses(user))
        .order_by(Department.name, Course.code, Semester.number)
    )
    return [
        PlannedSemesterOut(
            id=semester.id,
            number=semester.number,
            course=semester.course,
            department=semester.course.department,
            sections=sorted(sections.get(semester.id, ())),
        )
        for semester in semesters
    ]


@router.get("/sections/{semester_id}/{section}")
def section_timetable(
    semester_id: Id, section: Section, db: DbSession, user: Planner
) -> SectionTimetableOut:
    classes = [
        a
        for a in visible_classes(db, user)
        if (a.subject.semester_id, a.section) == (semester_id, section)
    ]
    if not classes:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This section has no classes this year")
    return SectionTimetableOut(
        periods=periods(),
        slots=slots(db, SubjectAssignment.id.in_([a.id for a in classes])),
        classes=[assignment_out(a) for a in classes],
    )


# --- Changes ---


def check_change(db: Session, data: SlotIn, slot_id: int | None = None) -> SubjectAssignment:
    """The class of a slot, if it can take place then. Call after lock_timetable()."""
    if data.period > len(settings.period_times):
        raise HTTPException(status.HTTP_409_CONFLICT, "The college day has no such period")
    assignment = get_or_404(db, SubjectAssignment, data.assignment_id)
    if assignment.academic_year != current_academic_year():
        raise HTTPException(status.HTTP_409_CONFLICT, "This class is not from this year")
    check_slot(db, data, assignment, ignore=slot_id)
    return assignment


@router.post("/slots", dependencies=[admin_only], status_code=status.HTTP_201_CREATED)
def add_slot(data: SlotIn, db: DbSession) -> SlotOut:
    """Put a class into the timetable, unless teacher, section or room are busy."""
    lock_timetable(db)
    assignment = check_change(db, data)
    slot = TimetableSlot(**data.model_dump())
    db.add(slot)
    save(db)
    return slot_out(slot, assignment)


@router.put("/slots/{slot_id}", dependencies=[admin_only])
def change_slot(slot_id: Id, data: SlotIn, db: DbSession) -> SlotOut:
    """Change the class, room, day or period, if everyone is free then too."""
    lock_timetable(db)
    slot = db.get(TimetableSlot, slot_id)
    if slot is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This class was removed from the timetable")
    assignment = check_change(db, data, slot_id)
    for field, value in data.model_dump().items():
        setattr(slot, field, value)
    save(db)
    return slot_out(slot, assignment)


@router.delete(
    "/slots/{slot_id}", dependencies=[admin_only], status_code=status.HTTP_204_NO_CONTENT
)
def remove_slot(slot_id: Id, db: DbSession) -> None:
    """Free one period. The class and its attendance are kept."""
    slot = db.get(TimetableSlot, slot_id)
    if slot is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This period is already free")
    db.delete(slot)
    save(db)
