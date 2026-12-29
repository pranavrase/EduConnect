"""Clash checks: nobody and no room can be in two places at once.

The rules compare several tables, so a unique constraint cannot express them.
Instead, every change to the timetable first takes one lock. Changes then run
one after another, and each one sees the result of the one before it.
"""

from fastapi import HTTPException, status
from sqlalchemy import ColumnElement, and_, func, select, tuple_
from sqlalchemy.orm import Session

from app.models import Subject, SubjectAssignment, TimetableSlot
from app.schemas import SlotIn

LOCK_KEY = 4_201  # any number that nothing else in this database uses


def lock_timetable(db: Session) -> None:
    """Wait for other timetable changes. Released by commit or rollback."""
    db.execute(select(func.pg_advisory_xact_lock(LOCK_KEY)))


def find_clash(
    db: Session,
    assignment: SubjectAssignment,
    times: list[tuple[int, int]],
    condition: ColumnElement[bool],
    ignore: int | None = None,
) -> TimetableSlot | None:
    """A slot of the same year at one of `times` (weekday, period).

    `ignore` is the id of a slot that is being changed: it cannot clash with itself.
    """
    return db.scalar(
        select(TimetableSlot)
        .join(TimetableSlot.assignment)
        .join(SubjectAssignment.subject)
        .where(
            SubjectAssignment.academic_year == assignment.academic_year,
            tuple_(TimetableSlot.weekday, TimetableSlot.period).in_(times),
            condition,
            TimetableSlot.id != (ignore or 0),
        )
        .limit(1)
    )


def refuse(message: str) -> None:
    raise HTTPException(status.HTTP_409_CONFLICT, message)


def class_name(assignment: SubjectAssignment) -> str:
    return f"{assignment.subject.name} ({assignment.course.code} {assignment.section})"


def check_slot(
    db: Session, slot: SlotIn, assignment: SubjectAssignment, ignore: int | None = None
) -> None:
    """Section, teacher and room must be free. For a change, `ignore` is the slot's id."""
    times = [(slot.weekday, slot.period)]
    same_section = and_(
        Subject.semester_id == assignment.subject.semester_id,
        SubjectAssignment.section == assignment.section,
    )
    if clash := find_clash(db, assignment, times, same_section, ignore):
        refuse(f"This section already has {clash.assignment.subject.name} at this time")
    check_teacher(db, assignment, assignment.faculty_id, times, ignore)
    if slot.room and (
        clash := find_clash(db, assignment, times, TimetableSlot.room == slot.room, ignore)
    ):
        refuse(f"Room {slot.room} is used by {class_name(clash.assignment)} at this time")


def check_teacher(
    db: Session,
    assignment: SubjectAssignment,
    faculty_id: int,
    times: list[tuple[int, int]],
    ignore: int | None = None,
) -> None:
    other_class = and_(
        SubjectAssignment.faculty_id == faculty_id, SubjectAssignment.id != assignment.id
    )
    if clash := find_clash(db, assignment, times, other_class, ignore):
        teacher = clash.assignment.faculty.user.full_name
        refuse(f"{teacher} already teaches {class_name(clash.assignment)} at this time")


def check_new_teacher(db: Session, assignment: SubjectAssignment, faculty_id: int) -> None:
    """The new teacher must be free whenever this class takes place."""
    times = db.execute(
        select(TimetableSlot.weekday, TimetableSlot.period).where(
            TimetableSlot.assignment_id == assignment.id
        )
    ).all()
    if times:
        check_teacher(db, assignment, faculty_id, [tuple(time) for time in times])
