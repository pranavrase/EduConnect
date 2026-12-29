"""E-notes: PDF files that teachers share with their classes.

Students can open the notes of classes they are enrolled in, teachers those of
their own classes, HODs those of their department and the admin all of them.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import ColumnElement, func, or_, select, true
from sqlalchemy.orm import Session, contains_eager, undefer

from app.academic import current_academic_year
from app.crud import save
from app.deps import CurrentUser, DbSession, require_roles
from app.models import (
    Course,
    Enrollment,
    Faculty,
    Note,
    Role,
    Semester,
    Student,
    Subject,
    SubjectAssignment,
    User,
)
from app.pdf import pdf_response, read_pdf
from app.routers.classes import assignment_out, assignment_query
from app.schemas import Id, Name, NoteClassOut, NoteOut, NotePage
from app.semesters import Semesters, semester_numbers

router = APIRouter(prefix="/notes", tags=["E-notes"])

PAGE_SIZE = 20


def taught_by(user: User) -> ColumnElement[bool]:
    return SubjectAssignment.faculty_id.in_(select(Faculty.id).where(Faculty.user_id == user.id))


def visible_to(user: User) -> ColumnElement[bool]:
    """The classes whose notes this user may read. Needs a join to Course."""
    if user.role == Role.ADMIN:
        return true()
    if user.role == Role.STUDENT:
        enrolled = (
            select(Enrollment.assignment_id)
            .join(Enrollment.student)
            .where(Student.user_id == user.id)
        )
        return SubjectAssignment.id.in_(enrolled)
    if user.role == Role.HOD:
        own = select(Faculty.department_id).where(Faculty.user_id == user.id)
        return or_(taught_by(user), Course.department_id.in_(own))
    return taught_by(user)


def may_change(assignment: SubjectAssignment, user: User) -> bool:
    """The class's teacher adds and removes notes. The admin can remove them."""
    return assignment.faculty.user_id == user.id


def note_out(note: Note, assignment: SubjectAssignment, user: User) -> NoteOut:
    return NoteOut(
        id=note.id,
        title=note.title,
        size=note.size,
        created_at=note.created_at,
        assignment=assignment_out(assignment),
        can_delete=user.role == Role.ADMIN or may_change(assignment, user),
    )


@router.get("/classes")
def list_note_classes(db: DbSession, user: CurrentUser) -> list[NoteClassOut]:
    """Classes that have notes, and those this user can add notes to."""
    with_notes = set(db.scalars(select(Note.assignment_id).distinct()))
    year = current_academic_year()
    result = []
    for assignment in db.scalars(assignment_query().where(visible_to(user))):
        can_upload = may_change(assignment, user) and assignment.academic_year == year
        if can_upload or assignment.id in with_notes:
            result.append(
                NoteClassOut(**assignment_out(assignment).model_dump(), can_upload=can_upload)
            )
    return result


@router.get("")
def list_notes(
    db: DbSession,
    user: CurrentUser,
    choice: Semesters,
    assignment_id: Id | None = None,
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
) -> NotePage:
    """The notes this user may read, newest first. The files are not included."""
    query = (
        assignment_query()
        .join(Note, Note.assignment_id == SubjectAssignment.id)
        .where(visible_to(user))
        .add_columns(Note)
        .order_by(None)
    )
    semesters = semester_numbers(db, query)
    query = query.where(choice.condition)
    if assignment_id is not None:
        query = query.where(SubjectAssignment.id == assignment_id)
    rows = db.execute(
        query.order_by(Note.created_at.desc(), Note.id.desc())
        .limit(PAGE_SIZE)
        .offset((page - 1) * PAGE_SIZE)
    )
    return NotePage(
        items=[note_out(note, assignment, user) for assignment, note in rows],
        total=db.scalar(query.with_only_columns(func.count(Note.id))),
        page_size=PAGE_SIZE,
        semesters=semesters,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def upload_note(
    db: DbSession,
    assignment_id: Annotated[Id, Form()],
    title: Annotated[Name, Form()],
    file: UploadFile,
    user: User = Depends(require_roles(Role.FACULTY, Role.HOD)),
) -> NoteOut:
    """Add a PDF to a class the user teaches this year."""
    assignment = db.scalar(
        assignment_query().where(
            SubjectAssignment.id == assignment_id,
            SubjectAssignment.academic_year == current_academic_year(),
            taught_by(user),
        )
    )
    if assignment is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Class not found")
    content = read_pdf(file)
    note = Note(assignment=assignment, title=title, size=len(content), content=content)
    db.add(note)
    save(db)
    return note_out(note, assignment, user)


def find_note(db: Session, note_id: int, user: User, *options) -> Note:
    note = db.scalar(
        select(Note)
        .join(Note.assignment)
        .join(SubjectAssignment.subject)
        .join(Subject.semester)
        .join(Semester.course)
        .where(Note.id == note_id, visible_to(user))
        .options(contains_eager(Note.assignment), *options)
    )
    if note is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Note not found")
    return note


@router.get("/{note_id}/file")
def download_note(note_id: Id, db: DbSession, user: CurrentUser) -> Response:
    note = find_note(db, note_id, user, undefer(Note.content))
    return pdf_response(note.content, f"note-{note.id}.pdf")


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: Id, db: DbSession, user: CurrentUser) -> None:
    note = find_note(db, note_id, user)
    if user.role != Role.ADMIN and not may_change(note.assignment, user):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Only the teacher of this class can delete its notes"
        )
    db.delete(note)
    save(db)
