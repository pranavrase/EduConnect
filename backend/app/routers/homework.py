"""Homework: teachers set work, students submit a PDF, teachers mark it.

The app calls this "Assignments". In the code an assignment is a class, so
here it is homework. HODs can look at the homework of their department and the
admin at all of it, but only the teacher of the class sets and marks it.
"""

from datetime import date, datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.academic import current_academic_year
from app.crud import save
from app.deps import CurrentUser, DbSession, require_roles
from app.models import (
    Enrollment,
    Homework,
    Role,
    Student,
    Submission,
    SubjectAssignment,
    User,
)
from app.pdf import pdf_response, read_pdf
from app.routers.classes import CLASS_NOT_FOUND, assignment_out, assignment_query
from app.routers.fees import conflict
from app.routers.notes import may_change, taught_by, visible_to
from app.schemas import (
    HomeworkCreate,
    HomeworkDetailOut,
    HomeworkOut,
    HomeworkPage,
    HomeworkStudentOut,
    HomeworkUpdate,
    Id,
    SubmissionMarkIn,
    SubmissionOut,
)
from app.semesters import Semesters, semester_numbers

router = APIRouter(tags=["Homework"])

PAGE_SIZE = 20
Teacher = Annotated[User, Depends(require_roles(Role.FACULTY, Role.HOD))]
Staff = Annotated[User, Depends(require_roles(Role.ADMIN, Role.HOD, Role.FACULTY))]
StudentUser = Annotated[User, Depends(require_roles(Role.STUDENT))]


def homework_query(user: User):
    """The homework this user may see, as (class, homework) rows."""
    return (
        assignment_query()
        .join(Homework, Homework.assignment_id == SubjectAssignment.id)
        .where(visible_to(user))
        .add_columns(Homework)
        .order_by(None)
    )


def can_submit(homework: Homework, submission: Submission | None) -> bool:
    """Until the due date a file can be replaced, unless it is already marked.
    After it, late work can be handed in once, if the teacher allows that."""
    if submission is not None and submission.score is not None:
        return False
    if date.today() <= homework.due_on:
        return True
    return homework.allow_late and submission is None


def homework_out(homework: Homework, user: User, **extra) -> HomeworkOut:
    return HomeworkOut(
        id=homework.id,
        title=homework.title,
        instructions=homework.instructions,
        due_on=homework.due_on,
        allow_late=homework.allow_late,
        max_marks=homework.max_marks,
        assignment=assignment_out(homework.assignment),
        is_over=homework.due_on < date.today(),
        can_change=may_change(homework.assignment, user),
        **extra,
    )


def staff_out(db: Session, items: list[Homework], user: User) -> list[HomeworkOut]:
    counts = {
        homework_id: (submitted, submitted - marked)
        for homework_id, submitted, marked in db.execute(
            select(Submission.homework_id, func.count(), func.count(Submission.score))
            .where(Submission.homework_id.in_([homework.id for homework in items]))
            .group_by(Submission.homework_id)
        )
    }
    result = []
    for homework in items:
        submitted, to_mark = counts.get(homework.id, (0, 0))
        result.append(homework_out(homework, user, submitted=submitted, to_mark=to_mark))
    return result


def student_out(db: Session, items: list[Homework], user: User) -> list[HomeworkOut]:
    """With the student's own submissions. Never anyone else's."""
    own = {
        submission.homework_id: submission
        for submission in db.scalars(
            select(Submission)
            .join(Submission.enrollment)
            .join(Enrollment.student)
            .where(
                Student.user_id == user.id,
                Submission.homework_id.in_([homework.id for homework in items]),
            )
        )
    }
    return [
        homework_out(
            homework,
            user,
            submission=SubmissionOut.model_validate(own[homework.id])
            if homework.id in own
            else None,
            can_submit=can_submit(homework, own.get(homework.id)),
        )
        for homework in items
    ]


@router.get("/homework")
def list_homework(
    db: DbSession,
    user: CurrentUser,
    choice: Semesters,
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
) -> HomeworkPage:
    """The homework this user may see, latest due date first."""
    query = homework_query(user)
    semesters = semester_numbers(db, query)
    query = query.where(choice.condition)
    rows = db.execute(
        query.order_by(Homework.due_on.desc(), Homework.id.desc())
        .limit(PAGE_SIZE)
        .offset((page - 1) * PAGE_SIZE)
    )
    items = [homework for _, homework in rows]
    show = student_out if user.role == Role.STUDENT else staff_out
    return HomeworkPage(
        items=show(db, items, user),
        total=db.scalar(query.with_only_columns(func.count(Homework.id))),
        page_size=PAGE_SIZE,
        semesters=semesters,
    )


# --- Teachers ---


def find_homework(db: Session, homework_id: int, user: User) -> Homework:
    row = db.execute(homework_query(user).where(Homework.id == homework_id)).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Assignment not found")
    return row[1]


def get_own_homework(homework_id: Id, db: DbSession, user: Teacher) -> Homework:
    """Homework of a class the user teaches, locked so that changes and marks
    happen one after the other."""
    homework = find_homework(db, homework_id, user)
    if not may_change(homework.assignment, user):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Only the teacher of this class can change this"
        )
    db.refresh(homework, with_for_update=True)
    return homework


@router.post("/homework", status_code=status.HTTP_201_CREATED)
def create_homework(data: HomeworkCreate, db: DbSession, user: Teacher) -> HomeworkOut:
    assignment = db.scalar(
        assignment_query().where(
            SubjectAssignment.id == data.assignment_id,
            SubjectAssignment.academic_year == current_academic_year(),
            taught_by(user),
        )
    )
    if assignment is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, CLASS_NOT_FOUND)
    if data.due_on < date.today():
        raise conflict("The due date has already passed")
    homework = Homework(assignment=assignment, **data.model_dump(exclude={"assignment_id"}))
    db.add(homework)
    save(db)
    return staff_out(db, [homework], user)[0]


@router.get("/homework/{homework_id}")
def get_homework(homework_id: Id, db: DbSession, user: Staff) -> HomeworkDetailOut:
    """Homework with every student of the class, whether they submitted or not."""
    homework = find_homework(db, homework_id, user)
    rows = db.execute(
        select(Enrollment.id, Student.roll_number, User.full_name, Submission)
        .join(Enrollment.student)
        .join(Student.user)
        .outerjoin(
            Submission,
            (Submission.enrollment_id == Enrollment.id) & (Submission.homework_id == homework.id),
        )
        .where(Enrollment.assignment_id == homework.assignment_id)
        .order_by(Student.roll_number)
    )
    return HomeworkDetailOut(
        homework=staff_out(db, [homework], user)[0],
        students=[
            HomeworkStudentOut(
                enrollment_id=id_,
                roll_number=roll,
                full_name=name,
                submission=SubmissionOut.model_validate(submission) if submission else None,
            )
            for id_, roll, name, submission in rows
        ],
    )


@router.put("/homework/{homework_id}")
def update_homework(
    data: HomeworkUpdate,
    db: DbSession,
    user: Teacher,
    homework: Homework = Depends(get_own_homework),
) -> HomeworkOut:
    highest = db.scalar(
        select(func.max(Submission.score)).where(Submission.homework_id == homework.id)
    )
    if highest is not None and data.max_marks < highest:
        raise conflict(f"A student already has {highest.normalize():f} marks")
    for field, value in data.model_dump().items():
        setattr(homework, field, value)
    save(db)
    return staff_out(db, [homework], user)[0]


@router.delete("/homework/{homework_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_homework(db: DbSession, homework: Homework = Depends(get_own_homework)) -> None:
    db.delete(homework)
    save(db, in_use="Students have submitted work, so this assignment cannot be deleted.")


@router.put("/submissions/{submission_id}/marks")
def mark_submission(
    submission_id: Id, data: SubmissionMarkIn, db: DbSession, user: Teacher
) -> SubmissionOut:
    """Give marks and feedback, change them, or take them back."""
    submission = find_submission(db, submission_id, user)
    homework = get_own_homework(submission.homework_id, db, user)
    # A student who replaces the file locks this row too.
    db.refresh(submission, with_for_update=True)
    if submission.submitted_at != data.submitted_at:
        raise conflict("The student has sent a new file. Reload the page and look at it first.")
    if data.score is not None and data.score > homework.max_marks:
        raise conflict(f"This assignment is out of {homework.max_marks}")
    submission.score = data.score
    submission.feedback = (data.feedback or None) if data.score is not None else None
    save(db)
    return SubmissionOut.model_validate(submission)


# --- Students ---


@router.put("/homework/{homework_id}/submission")
def submit_homework(
    homework_id: Id, file: UploadFile, db: DbSession, user: StudentUser
) -> HomeworkOut:
    """Hand in a PDF, or replace the one handed in before."""
    homework = find_homework(db, homework_id, user)
    content = read_pdf(file)
    enrollment = db.scalar(
        select(Enrollment)
        .join(Enrollment.student)
        .where(Enrollment.assignment_id == homework.assignment_id, Student.user_id == user.id)
    )
    submission = db.scalar(
        select(Submission)
        .where(Submission.homework_id == homework.id, Submission.enrollment_id == enrollment.id)
        .with_for_update()
    )
    if not can_submit(homework, submission):
        if submission is not None and submission.score is not None:
            raise conflict("Your work is already marked")
        raise conflict("The due date has passed")
    if submission is None:
        submission = Submission(homework=homework, enrollment=enrollment)
        db.add(submission)
    submission.content = content
    submission.size = len(content)
    submission.submitted_at = datetime.now(timezone.utc)
    save(db, duplicate="Your work was just submitted. Reload the page.")
    return student_out(db, [homework], user)[0]


# --- The files ---


def find_submission(db: Session, submission_id: int, user: User) -> Submission:
    """A submission that this user may open: a student's own, or one of a class
    whose homework a member of staff may see."""
    submission = db.get(Submission, submission_id)
    not_found = HTTPException(status.HTTP_404_NOT_FOUND, "Submission not found")
    if submission is None:
        raise not_found
    if user.role == Role.STUDENT:
        if submission.enrollment.student.user_id != user.id:
            raise not_found
    elif not db.execute(
        homework_query(user).where(Homework.id == submission.homework_id)
    ).first():
        raise not_found
    return submission


@router.get("/submissions/{submission_id}/file")
def download_submission(submission_id: Id, db: DbSession, user: CurrentUser) -> Response:
    submission = find_submission(db, submission_id, user)
    return pdf_response(submission.content, f"submission-{submission.id}.pdf")
