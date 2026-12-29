"""Anonymous teacher feedback.

The admin opens a round once per term. Students then rate each of their classes
once. What they say is saved without their name, see FeedbackReceipt in models.py.

Results are shown only after the round has closed, and only for classes with
enough answers. Otherwise someone could watch the average change after each
answer and work out who gave it. For the same reason a closed round stays closed.
"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import ColumnElement, and_, func, select
from sqlalchemy.orm import Session

from app.crud import save
from app.deps import DbSession, require_roles
from app.feedback import MIN_RESPONSES, QUESTIONS
from app.models import (
    Enrollment,
    FeedbackReceipt,
    FeedbackResponse,
    FeedbackRound,
    Role,
    Semester,
    Student,
    SubjectAssignment,
    User,
)
from app.routers.classes import admin_only, assignment_out, assignment_query
from app.routers.notes import visible_to
from app.schemas import (
    AverageOut,
    FeedbackClassOut,
    FeedbackIn,
    FeedbackResultOut,
    FeedbackResultsOut,
    FeedbackRoundCreate,
    FeedbackRoundOut,
    FeedbackRoundUpdate,
    Id,
    MyFeedbackOut,
    QuestionOut,
)

router = APIRouter(tags=["Feedback"])
staff = Depends(require_roles(Role.ADMIN, Role.HOD, Role.FACULTY))
student_only = Depends(require_roles(Role.STUDENT))


def round_status(round_: FeedbackRound) -> str:
    today = date.today()
    if today < round_.opens_on:
        return "planned"
    return "open" if today <= round_.closes_on else "closed"


def round_out(round_: FeedbackRound) -> FeedbackRoundOut:
    return FeedbackRoundOut(
        id=round_.id,
        academic_year=round_.academic_year,
        odd_semesters=round_.odd_semesters,
        opens_on=round_.opens_on,
        closes_on=round_.closes_on,
        status=round_status(round_),
    )


def find_round(db: Session, round_id: int) -> FeedbackRound:
    round_ = db.get(FeedbackRound, round_id)
    if round_ is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Feedback round not found")
    return round_


def in_round() -> ColumnElement[bool]:
    """Matches classes with the rounds they belong to. Needs a join to Semester."""
    return and_(
        SubjectAssignment.academic_year == FeedbackRound.academic_year,
        (Semester.number % 2 == 1) == FeedbackRound.odd_semesters,
    )


# --- Rounds ---


@router.get("/feedback/rounds", dependencies=[staff])
def list_rounds(db: DbSession) -> list[FeedbackRoundOut]:
    rounds = db.scalars(select(FeedbackRound).order_by(FeedbackRound.opens_on.desc()))
    return [round_out(round_) for round_ in rounds]


def check_closing_day(closes_on: date) -> None:
    if closes_on < date.today():
        raise HTTPException(status.HTTP_409_CONFLICT, "The last day cannot be in the past")


@router.post(
    "/feedback/rounds", status_code=status.HTTP_201_CREATED, dependencies=[admin_only]
)
def create_round(data: FeedbackRoundCreate, db: DbSession) -> FeedbackRoundOut:
    check_closing_day(data.closes_on)
    round_ = FeedbackRound(**data.model_dump())
    db.add(round_)
    save(db, duplicate="There is already a feedback round for these semesters and this year")
    return round_out(round_)


@router.put("/feedback/rounds/{round_id}", dependencies=[admin_only])
def update_round(round_id: Id, data: FeedbackRoundUpdate, db: DbSession) -> FeedbackRoundOut:
    """Move the dates of a round that has not closed yet."""
    round_ = find_round(db, round_id)
    if round_status(round_) == "closed":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This round has closed and its results are visible, so it cannot be opened again",
        )
    check_closing_day(data.closes_on)
    round_.opens_on, round_.closes_on = data.opens_on, data.closes_on
    save(db)
    return round_out(round_)


@router.delete(
    "/feedback/rounds/{round_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[admin_only],
)
def delete_round(round_id: Id, db: DbSession) -> None:
    db.delete(find_round(db, round_id))
    save(db, in_use="Students have given feedback in this round, so it cannot be deleted.")


# --- Results ---


@router.get("/feedback/rounds/{round_id}/results")
def round_results(round_id: Id, db: DbSession, user: User = staff) -> FeedbackResultsOut:
    """The classes this user may see: their own, their department's or all."""
    round_ = find_round(db, round_id)
    classes = db.scalars(
        assignment_query()
        .join(FeedbackRound, in_round())
        .where(FeedbackRound.id == round_id, visible_to(user))
    ).all()
    questions = [getattr(FeedbackResponse, key) for key in QUESTIONS]
    of_round = FeedbackResponse.round_id == round_id
    rows = {
        row.assignment_id: row
        for row in db.execute(
            select(
                FeedbackResponse.assignment_id,
                func.count().label("responses"),
                *(func.avg(column).label(column.key) for column in questions),
            )
            .where(of_round)
            .group_by(FeedbackResponse.assignment_id)
        )
    }
    closed = round_status(round_) == "closed"
    shown = {id_ for id_, row in rows.items() if closed and row.responses >= MIN_RESPONSES}
    visible = [class_.id for class_ in classes if class_.id in shown]
    comments: dict[int, list[str]] = {id_: [] for id_ in visible}
    for id_, comment in db.execute(
        select(FeedbackResponse.assignment_id, FeedbackResponse.comment)
        .where(
            of_round,
            FeedbackResponse.assignment_id.in_(visible),
            FeedbackResponse.comment.is_not(None),
        )
        .order_by(FeedbackResponse.id)  # random ids, so not the order of sending
    ):
        comments[id_].append(comment)

    results = []
    for class_ in classes:
        row = rows.get(class_.id)
        averages = []
        if class_.id in shown:
            averages = [
                AverageOut(key=key, text=text, average=round(getattr(row, key), 1))
                for key, text in QUESTIONS.items()
            ]
        results.append(
            FeedbackResultOut(
                assignment=assignment_out(class_),
                responses=row.responses if row else 0,
                averages=averages,
                overall=round(sum(getattr(row, key) for key in QUESTIONS) / len(QUESTIONS), 1)
                if averages
                else None,
                comments=comments.get(class_.id, []),
            )
        )
    return FeedbackResultsOut(
        round=round_out(round_), min_responses=MIN_RESPONSES, classes=results
    )


# --- Students ---


def open_classes(user: User):
    """The student's classes for which feedback is open today."""
    today = date.today()
    return (
        assignment_query()
        .join(FeedbackRound, in_round())
        .join(Enrollment, Enrollment.assignment_id == SubjectAssignment.id)
        .join(Enrollment.student)
        .where(
            Student.user_id == user.id,
            FeedbackRound.opens_on <= today,
            FeedbackRound.closes_on >= today,
        )
    )


@router.get("/my/feedback")
def my_feedback(db: DbSession, user: User = student_only) -> MyFeedbackOut:
    """What the student can give feedback on, and where they already have."""
    rows = db.execute(
        open_classes(user)
        .outerjoin(
            FeedbackReceipt,
            and_(
                FeedbackReceipt.round_id == FeedbackRound.id,
                FeedbackReceipt.enrollment_id == Enrollment.id,
            ),
        )
        .add_columns(FeedbackRound, FeedbackReceipt.enrollment_id)
    )
    return MyFeedbackOut(
        questions=[QuestionOut(key=key, text=text) for key, text in QUESTIONS.items()],
        min_responses=MIN_RESPONSES,
        classes=[
            FeedbackClassOut(
                round_id=round_.id,
                closes_on=round_.closes_on,
                assignment=assignment_out(class_),
                given=receipt is not None,
            )
            for class_, round_, receipt in rows
        ],
    )


@router.post("/my/feedback", status_code=status.HTTP_204_NO_CONTENT)
def give_feedback(data: FeedbackIn, db: DbSession, user: User = student_only) -> None:
    """Rate one class, once. It cannot be changed, as nobody knows whose it is."""
    enrollment_id = db.scalar(
        open_classes(user)
        .where(FeedbackRound.id == data.round_id, SubjectAssignment.id == data.assignment_id)
        .with_only_columns(Enrollment.id)
        .order_by(None)
    )
    if enrollment_id is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "Feedback is not open for this class"
        )
    db.add(FeedbackReceipt(round_id=data.round_id, enrollment_id=enrollment_id))
    db.add(FeedbackResponse(**{**data.model_dump(), "comment": data.comment or None}))
    save(db, duplicate="You have already given feedback for this class")
